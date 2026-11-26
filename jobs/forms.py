from django import forms
from django.utils import timezone

from accounts.forms import TailwindMixin   # reuse the Tailwind classes from the accounts app

from .models import Job


class JobForm(TailwindMixin, forms.ModelForm):
    class Meta:
        model = Job
        fields = [
            'title', 'category', 'job_type', 'location', 'vacancy', 'experience',
            'min_salary', 'max_salary', 'application_deadline', 'terminate_at',
            'skills', 'job_description', 'responsibilities', 'requirements', 'benefits', 'map_url',
        ]
        labels = {
            'min_salary': 'Minimum salary (₹ / year)',
            'max_salary': 'Maximum salary (₹ / year)',
            'application_deadline': 'Applications close on',
            'terminate_at': 'Job closes on',
            'map_url': 'Google Maps embed URL',
        }
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Python Developer'}),
            'location': forms.TextInput(attrs={'placeholder': 'City, Remote or Hybrid'}),
            'experience': forms.TextInput(attrs={'placeholder': 'e.g. 2–3 years'}),
            'skills': forms.TextInput(attrs={'placeholder': 'Python, Django, REST (comma separated)'}),
            # format= is needed so the edit page shows saved dates (the browser's date picker wants YYYY-MM-DD)
            'application_deadline': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'terminate_at': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'job_description': forms.Textarea(attrs={'rows': 5, 'placeholder': 'What is this job about?'}),
            'responsibilities': forms.Textarea(attrs={'rows': 4, 'placeholder': 'One per line'}),
            'requirements': forms.Textarea(attrs={'rows': 4, 'placeholder': 'One per line'}),
            'benefits': forms.Textarea(attrs={'rows': 4, 'placeholder': 'One per line'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The model allows these to be blank (it has defaults), but a blank date in the
        # form would save NULL and crash. Making them required shows the defaults instead.
        self.fields['application_deadline'].required = True
        self.fields['terminate_at'].required = True

    def clean(self):
        """clean() checks fields *against each other*. clean_<field>() checks one field alone."""
        cleaned = super().clean()

        low, high = cleaned.get('min_salary'), cleaned.get('max_salary')
        if low is not None and low < 0:
            self.add_error('min_salary', "Salary can't be negative.")
        if low is not None and high is not None and low > high:
            self.add_error('max_salary', 'Maximum salary must be at least the minimum.')

        deadline, closes = cleaned.get('application_deadline'), cleaned.get('terminate_at')
        if deadline and closes and closes < deadline:
            self.add_error('terminate_at', 'The job must close on or after the application deadline.')
        # _state.adding is True only for a job that isn't saved yet. (Checking "not self.instance.pk"
        # doesn't work here: the UUID primary key is generated before the job is ever saved.)
        if deadline and deadline < timezone.localdate() and self.instance._state.adding:
            self.add_error('application_deadline', "The deadline can't be in the past.")

        return cleaned