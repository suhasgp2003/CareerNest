from django import forms
from django.contrib.auth import password_validation
from phonenumber_field.formfields import PhoneNumberField

from .models import Candidate, Company, User


# ---------------------------------------------------------------
# 1. Tailwind classes for inputs (replaces Bootstrap's "form-control")
# ---------------------------------------------------------------
INPUT_CLASSES = (
    'block w-full rounded-lg border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-ink '
    'placeholder:text-gray-400 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 '
    'aria-invalid:border-red-500 aria-invalid:ring-red-100'
)
FILE_CLASSES = (
    'block w-full text-sm text-muted file:mr-4 file:rounded-lg file:border-0 file:bg-brand-soft '
    'file:px-4 file:py-2 file:text-sm file:font-semibold file:text-brand hover:file:bg-brand/20'
)


class TailwindMixin:
    """Adds the Tailwind classes to every field, so we don't write attrs={'class': ...} 30 times."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.FileInput):
                field.widget.attrs['class'] = FILE_CLASSES
            else:
                # Keep any extra classes a widget already has (e.g. text-center on the OTP inputs)
                extra = field.widget.attrs.get('class', '')
                field.widget.attrs['class'] = f'{INPUT_CLASSES} {extra}'.strip()


# ---------------------------------------------------------------
# 2. Checks shared by both sign-up forms
# ---------------------------------------------------------------
class AccountChecksMixin:
    """clean_<fieldname>() runs automatically during form.is_valid()."""

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('This email is already registered.')
        return email

    def clean_phone_no(self):
        phone = self.cleaned_data['phone_no']
        if User.objects.filter(phone_no=phone).exists():
            raise forms.ValidationError('This phone number is already registered.')
        return phone

    def clean_password(self):
        password = self.cleaned_data['password']
        # Runs the AUTH_PASSWORD_VALIDATORS from settings.py (min length, too common, all numbers...)
        password_validation.validate_password(password)
        return password


# ---------------------------------------------------------------
# 3. Login
# ---------------------------------------------------------------
class LogInForm(TailwindMixin, forms.Form):
    # Named "username" because authenticate(username=..., password=...) expects that name.
    # At sign-up we store the email in User.username, so this is really the email.
    username = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={'placeholder': 'you@example.com', 'autocomplete': 'email'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Your password', 'autocomplete': 'current-password'}),
    )


# ---------------------------------------------------------------
# 4. Candidate sign-up (also reused for "Edit profile")
# ---------------------------------------------------------------
class RegisterCandidateForm(AccountChecksMixin, TailwindMixin, forms.ModelForm):
    # Extra fields that belong to User, not Candidate
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'placeholder': 'First name'}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'placeholder': 'Last name'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'placeholder': 'you@example.com'}))
    phone_no = PhoneNumberField(widget=forms.TextInput(attrs={'placeholder': '98765 43210'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Create a password'}))

    class Meta:
        model = Candidate
        fields = [
            'username', 'job_title', 'bio', 'location', 'profile_picture',
            'skills', 'experience_level', 'experience_description', 'resume',
            'degree', 'college_name', 'university_name', 'field_of_study',
            'projects', 'school_name', 'github_link', 'linkedin_link',
        ]
        # Only override what needs to differ from Django's default widget
        widgets = {
            'username': forms.TextInput(attrs={'placeholder': 'Choose a username'}),
            'job_title': forms.TextInput(attrs={'placeholder': 'e.g. Full-Stack Python Developer'}),
            'bio': forms.Textarea(attrs={'rows': 4, 'placeholder': 'A few lines about you'}),
            'location': forms.TextInput(attrs={'placeholder': 'City, Country'}),
            'skills': forms.TextInput(attrs={'placeholder': 'Python, Django, SQL'}),  # TextField → one-line input
            'experience_description': forms.Textarea(attrs={'rows': 4}),
            'projects': forms.Textarea(attrs={'rows': 4}),
            'github_link': forms.URLInput(attrs={'placeholder': 'https://github.com/you'}),
            'linkedin_link': forms.URLInput(attrs={'placeholder': 'https://linkedin.com/in/you'}),
        }

    def __init__(self, *args, edit_mode=False, **kwargs):
        super().__init__(*args, **kwargs)
        if edit_mode:
            # On "Edit profile" these can't be changed here, so remove them completely
            for name in ('email', 'phone_no', 'password'):
                del self.fields[name]


# ---------------------------------------------------------------
# 5. Company sign-up (also reused for "Edit company profile")
# ---------------------------------------------------------------
class RegisterCompanyForm(AccountChecksMixin, TailwindMixin, forms.ModelForm):
    email = forms.EmailField(widget=forms.EmailInput(attrs={'placeholder': 'Login email'}))
    phone_no = PhoneNumberField(widget=forms.TextInput(attrs={'placeholder': '98765 43210'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Create a password'}))

    class Meta:
        model = Company
        fields = [
            'company_username', 'company_display_name', 'contact_email',
            'contact_mobile_no', 'description', 'website', 'location', 'profile_picture',
        ]
        widgets = {
            'company_username': forms.TextInput(attrs={'placeholder': 'Choose a username'}),
            'company_display_name': forms.TextInput(attrs={'placeholder': 'Your company name'}),
            'contact_email': forms.EmailInput(attrs={'placeholder': 'Public contact email'}),
            'contact_mobile_no': forms.TextInput(attrs={'placeholder': 'Public phone (optional)'}),
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'What does your company do?'}),
            'website': forms.URLInput(attrs={'placeholder': 'https://yourcompany.com'}),
            'location': forms.TextInput(attrs={'placeholder': 'City, Country'}),
        }

    def __init__(self, *args, edit_mode=False, **kwargs):
        super().__init__(*args, **kwargs)
        if edit_mode:
            for name in ('email', 'phone_no', 'password'):
                del self.fields[name]


# ---------------------------------------------------------------
# 6. OTP verification (Phase 6)
# ---------------------------------------------------------------
class VerifyOTPForm(TailwindMixin, forms.Form):
    # Kept as text (not int) so a typo like "12a456" shows an error instead of crashing
    email_otp = forms.CharField(
        label='Code from email', min_length=6, max_length=6,
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric',            # phones show the number keypad
            'autocomplete': 'one-time-code',   # phones can auto-fill the SMS code
            'placeholder': '••••••',
            'class': 'text-center tracking-[0.5em]',
        }),
    )
    phone_otp = forms.CharField(
        label='Code from SMS', min_length=6, max_length=6,
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric',
            'autocomplete': 'one-time-code',
            'placeholder': '••••••',
            'class': 'text-center tracking-[0.5em]',
        }),
    )

    def __init__(self, *args, sms=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not sms:                      # demo mode: only the email code is asked for
            del self.fields['phone_otp']