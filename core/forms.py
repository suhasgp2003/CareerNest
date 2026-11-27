from django import forms

from accounts.forms import TailwindMixin
from accounts.models import Candidate, Company


class ContactForm(TailwindMixin, forms.Form):
    name = forms.CharField(max_length=80, widget=forms.TextInput(attrs={'placeholder': 'Your name', 'autocomplete': 'name'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'placeholder': 'you@example.com', 'autocomplete': 'email'}))
    subject = forms.CharField(max_length=120, widget=forms.TextInput(attrs={'placeholder': 'What is this about?'}))
    message = forms.CharField(max_length=3000, widget=forms.Textarea(attrs={'rows': 6, 'placeholder': 'How can we help?'}))

    # Honeypot: hidden from humans with CSS, but spam bots fill in every field they find.
    # If it has a value, the view quietly drops the message.
    website = forms.CharField(required=False, label='Leave this empty',
                              widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))

    def is_spam(self):
        return bool(self.cleaned_data.get('website'))


class CandidateUsernameForm(TailwindMixin, forms.ModelForm):
    # The model already has unique=True and username_validator, so the form checks both for free
    class Meta:
        model = Candidate
        fields = ['username']
        labels = {'username': 'New username'}


class CompanyUsernameForm(TailwindMixin, forms.ModelForm):
    class Meta:
        model = Company
        fields = ['company_username']
        labels = {'company_username': 'New username'}
