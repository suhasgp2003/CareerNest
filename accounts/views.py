import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from core.demo import demo_accounts

from .forms import LogInForm, RegisterCandidateForm, RegisterCompanyForm, VerifyOTPForm
from .mixins import CandidateRequiredMixin, CompanyRequiredMixin
from .models import User
from .tasks import delete_user, send_email_otp, send_sms


OTP_SECONDS = 180                  # each code works for 3 minutes
RESEND_WAIT_SECONDS = 45           # "Send new codes" unlocks after 45 seconds
UNVERIFIED_ACCOUNT_SECONDS = 600   # unverified accounts are deleted after 10 minutes
MAX_OTP_ATTEMPTS = 5               # wrong guesses allowed per set of codes


def sms_required():
    """On the public demo (DEMO_MODE) only the email code is needed: SMS costs money per message."""
    return not settings.DEMO_MODE


def start_otp_verification(request, email, phone, schedule_cleanup=True):
    """Create both OTPs, queue the email/SMS, and (on sign-up) schedule cleanup."""
    request.session['email'] = email
    request.session['phone_no'] = phone

    otp_email = secrets.randbelow(900000) + 100000   # random 6-digit number
    cache.set(f'{email}_OTP', otp_email, timeout=OTP_SECONDS)
    cache.set(f'{email}_OTP_resend', 1, timeout=RESEND_WAIT_SECONDS)
    cache.delete(f'{email}_OTP_attempts')            # new codes = fresh attempts
    send_email_otp.delay(otp_email, email)           # .delay() = run in the Celery worker

    if sms_required():
        otp_phone = secrets.randbelow(900000) + 100000
        cache.set(f'{phone}_OTP', otp_phone, timeout=OTP_SECONDS)
        send_sms.delay(otp_phone, phone)

    if schedule_cleanup:                             # only on sign-up, not on resend
        delete_user.apply_async(args=[email, phone], countdown=UNVERIFIED_ACCOUNT_SECONDS)


class Register(View):
    def get(self, request):
        form = RegisterCandidateForm()
        return render(request, 'accounts/register.html', {'form': form, 'not_company': True})

    def post(self, request):
        form = RegisterCandidateForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                user = User.objects.create_user(
                    username=form.cleaned_data['email'],
                    email=form.cleaned_data['email'],
                    phone_no=form.cleaned_data['phone_no'],
                    password=form.cleaned_data['password'],
                    first_name=form.cleaned_data['first_name'],
                    last_name=form.cleaned_data['last_name'],
                    user_type='candidate',
                )
                candidate = form.save(commit=False)
                candidate.user = user
                candidate.save()

            # Only after the database has really saved the user:
            start_otp_verification(request, user.email, str(user.phone_no))
            return redirect('verify-otp-page')

        return render(request, 'accounts/register.html', {'form': form, 'not_company': True})


class RegisterCompany(View):
    def get(self, request):
        form = RegisterCompanyForm()
        return render(request, 'accounts/register.html', {'form': form, 'not_company': False})

    def post(self, request):
        form = RegisterCompanyForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                user = User.objects.create_user(
                    username=form.cleaned_data['email'],
                    email=form.cleaned_data['email'],
                    phone_no=form.cleaned_data['phone_no'],
                    password=form.cleaned_data['password'],
                    user_type='company',
                )
                company = form.save(commit=False)
                company.user = user
                company.save()

            start_otp_verification(request, user.email, str(user.phone_no))
            return redirect('verify-otp-page')

        return render(request, 'accounts/register.html', {'form': form, 'not_company': False})


class VerifyOTP(View):
    template_name = 'accounts/verify_otp.html'

    def context(self, request, form):
        email = request.session.get('email')
        return {
            'form': form,
            'email': email,
            'sms_required': sms_required(),
            # django-redis can tell us how many seconds a key has left (0 if it's gone)
            'seconds_left': cache.ttl(f'{email}_OTP') or 0,
            'resend_wait': cache.ttl(f'{email}_OTP_resend') or 0,
        }

    def get(self, request):
        if not request.session.get('email'):          # nobody signed up in this browser
            return redirect('register-page')
        return render(request, self.template_name, self.context(request, VerifyOTPForm(sms=sms_required())))

    def post(self, request):
        email = request.session.get('email')
        phone = request.session.get('phone_no')
        if not email:
            return redirect('register-page')

        sms = sms_required()
        form = VerifyOTPForm(request.POST, sms=sms)
        if form.is_valid():
            expected_email = cache.get(f'{email}_OTP')
            expected_phone = cache.get(f'{phone}_OTP') if sms else None
            attempts_key = f'{email}_OTP_attempts'
            attempts = cache.get(attempts_key, 0)

            email_ok = form.cleaned_data['email_otp'] == str(expected_email)
            phone_ok = not sms or form.cleaned_data['phone_otp'] == str(expected_phone)

            if expected_email is None or (sms and expected_phone is None):
                form.add_error(None, 'These codes have expired. Use "Send new codes" below.')
            elif attempts >= MAX_OTP_ATTEMPTS:
                form.add_error(None, 'Too many wrong tries. Use "Send new codes" below.')
            elif not (email_ok and phone_ok):
                cache.set(attempts_key, attempts + 1, timeout=OTP_SECONDS)
                form.add_error(None, 'One or both codes are wrong.' if sms else 'That code is wrong.')
            else:
                user = User.objects.filter(email=email).first()
                if user is None:                       # delete_user already removed it
                    request.session.flush()
                    messages.error(request, 'Your sign-up expired. Please register again.')
                    return redirect('register-page')

                if user.user_type == 'candidate':
                    user.candidate.is_verified = True
                    user.candidate.save(update_fields=['is_verified'])
                else:
                    user.company.otp_verified = True
                    user.company.save(update_fields=['otp_verified'])

                # Clean up: codes and session data aren't needed anymore
                cache.delete_many([f'{email}_OTP', f'{phone}_OTP', f'{email}_OTP_resend', attempts_key])
                request.session.pop('email', None)
                request.session.pop('phone_no', None)

                messages.success(request, 'Verified! You can log in now.')
                return redirect('login-page')

        return render(request, self.template_name, self.context(request, form))


class ResendOTP(View):
    # POST only: anything that changes data (new codes, sends messages) should never be a GET link
    def post(self, request):
        email = request.session.get('email')
        phone = request.session.get('phone_no')
        if not email:
            return redirect('register-page')

        if not User.objects.filter(email=email).exists():
            request.session.flush()
            messages.error(request, 'Your sign-up expired. Please register again.')
            return redirect('register-page')

        if cache.get(f'{email}_OTP_resend'):
            messages.error(request, 'Please wait a few seconds before asking for new codes.')
        else:
            start_otp_verification(request, email, phone, schedule_cleanup=False)
            messages.success(request, 'New codes sent.')
        return redirect('verify-otp-page')


def is_verified(user):
    """Candidates and companies each have their own 'verified' flag."""
    if user.user_type == 'candidate':
        return user.candidate.is_verified
    if user.user_type == 'company':
        return user.company.otp_verified
    return False   # e.g. the superuser, who has no user_type: use /admin instead


class Login(View):
    def render_page(self, request, form):
        return render(request, 'accounts/login.html', {
            'form': form,
            'demo_accounts': demo_accounts(),        # empty unless DEMO_MODE is on
            'demo_password': settings.DEMO_PASSWORD,
        })

    def get(self, request):
        # Already logged in? No need to show the login page
        if request.user.is_authenticated:
            return redirect('home-page')
        return self.render_page(request, LogInForm())

    def post(self, request):
        form = LogInForm(request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data['username'].lower(),   # emails were saved in lowercase at sign-up
                password=form.cleaned_data['password'],
            )

            if user is None:
                form.add_error(None, 'Invalid email or password.')
            elif not is_verified(user):
                form.add_error(None, 'Please verify your email and phone number before logging in.')
            else:
                login(request, user)

                # If they were sent here from a protected page (?next=/dashboard/...), go back there
                next_url = request.POST.get('next') or request.GET.get('next')
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                return redirect('home-page')

        return self.render_page(request, form)


class EditCandidateProfile(CandidateRequiredMixin, View):
    template_name = 'accounts/register.html'
    extra = {'not_company': True, 'edit_profile': True}

    def get(self, request):
        user = request.user
        form = RegisterCandidateForm(instance=user.candidate, edit_mode=True,
                                     initial={'first_name': user.first_name, 'last_name': user.last_name})
        return render(request, self.template_name, {'form': form, **self.extra})

    def post(self, request):
        user = request.user
        # instance= → update this candidate instead of creating a new one
        form = RegisterCandidateForm(request.POST, request.FILES, instance=user.candidate, edit_mode=True)
        if form.is_valid():
            with transaction.atomic():
                form.save()
                user.first_name = form.cleaned_data['first_name']
                user.last_name = form.cleaned_data['last_name']
                user.save(update_fields=['first_name', 'last_name'])
            messages.success(request, 'Profile updated.')
            return redirect('candidate-dashboard-profile')
        return render(request, self.template_name, {'form': form, **self.extra})


class EditCompanyProfile(CompanyRequiredMixin, View):
    template_name = 'accounts/register.html'
    extra = {'not_company': False, 'edit_profile': True}

    def get(self, request):
        form = RegisterCompanyForm(instance=request.user.company, edit_mode=True)
        return render(request, self.template_name, {'form': form, **self.extra})

    def post(self, request):
        form = RegisterCompanyForm(request.POST, request.FILES, instance=request.user.company, edit_mode=True)
        if form.is_valid():
            form.save()
            messages.success(request, 'Company profile updated.')
            return redirect('company-dashboard-profile')
        return render(request, self.template_name, {'form': form, **self.extra})