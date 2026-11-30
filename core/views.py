from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views import View

from jobs.models import Job

from .demo import is_demo_account
from .forms import CandidateUsernameForm, CompanyUsernameForm, ContactForm
from .tasks import send_contact_email


class HomePageView(View):
    def get(self, request):
        jobs = Job.objects.filter(status='live').select_related('company').order_by('-created_at')[:8]
        return render(request, 'core/home.html', {'jobs': jobs})


class About(View):
    def get(self, request):
        return render(request, 'core/about.html')


class ContactUs(View):
    template_name = 'core/contact_us.html'

    def get(self, request):
        initial = {}
        if request.user.is_authenticated:            # save logged-in users some typing
            initial = {'name': request.user.get_full_name(), 'email': request.user.email}
        return render(request, self.template_name, {'form': ContactForm(initial=initial)})

    def post(self, request):
        form = ContactForm(request.POST)
        if form.is_valid():
            if not form.is_spam():                   # bots get the same "thanks", but nothing is sent
                data = form.cleaned_data
                send_contact_email.delay(data['name'], data['email'], data['subject'], data['message'])
            messages.success(request, "Thanks for your message! We'll get back to you soon.")
            return redirect('contact-us-page')
        return render(request, self.template_name, {'form': form})


def username_form(user, *args, **kwargs):
    """The right 'change username' form for this kind of account (None for e.g. the superuser)."""
    if user.user_type == 'candidate':
        return CandidateUsernameForm(*args, instance=user.candidate, **kwargs)
    if user.user_type == 'company':
        return CompanyUsernameForm(*args, instance=user.company, **kwargs)
    return None


def current_username(user):
    if user.user_type == 'candidate':
        return user.candidate.username
    if user.user_type == 'company':
        return user.company.company_username
    return user.username


class AccountSettings(LoginRequiredMixin, View):
    """GET shows both cards. POST here changes the username; the password card posts to ChangePassword."""
    template_name = 'core/settings.html'

    def render_page(self, request, name_form=None, password_form=None):
        return render(request, self.template_name, {
            'name_form': name_form or username_form(request.user, auto_id='id_name_%s'),
            'password_form': password_form or PasswordChangeForm(request.user, auto_id='id_pw_%s'),
            'current_username': current_username(request.user),
        })

    def get(self, request):
        return self.render_page(request)

    def post(self, request):
        form = username_form(request.user, request.POST, auto_id='id_name_%s')
        if form is None:
            return redirect('settings-page')
        if form.is_valid():
            try:
                form.save()
            except IntegrityError:                   # someone took the name in the split second since is_valid()
                form.add_error(None, 'That username was just taken. Please pick another.')
            else:
                messages.success(request, 'Username updated. Your public profile has a new address.')
                return redirect('settings-page')
        return self.render_page(request, name_form=form)


class ChangePassword(LoginRequiredMixin, View):
    def get(self, request):
        return redirect('settings-page')

    def post(self, request):
        if is_demo_account(request.user):
            # Shared demo login: a changed password would lock out every other visitor
            messages.error(request, "The demo accounts' password can't be changed. Sign up for your own account to try this.")
            return redirect('settings-page')
        # Django's own form: checks the old password, asks twice, runs AUTH_PASSWORD_VALIDATORS
        form = PasswordChangeForm(request.user, request.POST, auto_id='id_pw_%s')
        if form.is_valid():
            user = form.save()
            # Changing the password logs out every session, including this one.
            # This line tells Django the current session is still valid.
            update_session_auth_hash(request, user)
            messages.success(request, 'Password changed.')
            return redirect('settings-page')
        return AccountSettings().render_page(request, password_form=form)
