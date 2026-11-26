from django import forms
from django.utils import timezone

from accounts.forms import TailwindMixin
from applications.models import Application


class InterviewForm(TailwindMixin, forms.ModelForm):
    class Meta:
        model = Application
        fields = ['interview_date', 'interview_note']
        labels = {'interview_date': 'Date & time', 'interview_note': 'Details for the candidate'}
        widgets = {
            # datetime-local gives a date + time picker; the format must match what the browser sends
            'interview_date': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
            'interview_note': forms.Textarea(attrs={
                'rows': 3, 'placeholder': 'Meeting link or address, who they will meet, what to prepare…'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['interview_date'].required = True
        self.fields['interview_date'].input_formats = ['%Y-%m-%dT%H:%M']

    def clean_interview_date(self):
        when = self.cleaned_data['interview_date']
        if when <= timezone.now():
            raise forms.ValidationError('Pick a date and time in the future.')
        return when
