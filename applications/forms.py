from django import forms

from accounts.forms import TailwindMixin

from .models import Application


class ApplyForm(TailwindMixin, forms.ModelForm):
    # Only the cover letter comes from the user. candidate, job and status are set by the view,
    # so nobody can change them by editing the HTML.
    class Meta:
        model = Application
        fields = ['cover_letter']
        labels = {'cover_letter': 'Cover letter (optional)'}
        widgets = {
            'cover_letter': forms.Textarea(attrs={'rows': 4, 'placeholder': 'A few lines on why you are a good fit'}),
        }
