from django.urls import reverse
from django.utils import timezone

from notifications.services import notify


def notify_status_change(application):
    """Tell the candidate what just happened to their application."""
    job, company = application.job.title, application.job.company.company_display_name
    status = application.status

    if status == 'shortlisted':
        title, message = 'You were shortlisted', f'{company} shortlisted your application for "{job}".'
    elif status == 'interview_scheduled':
        # Dates are stored in UTC (USE_TZ = True); localtime() converts to India time before formatting
        when = timezone.localtime(application.interview_date).strftime('%A, %d %b %Y at %I:%M %p')
        title, message = 'Interview scheduled', f'{company} invited you to interview for "{job}" on {when}.'
        if application.interview_note:
            message += f'\n\nDetails: {application.interview_note}'
    elif status == 'interviewed':
        title = 'Interview completed'
        message = f'Thanks for interviewing with {company} for "{job}". They will be in touch.'
    elif status == 'offered':
        title, message = 'You got an offer!', f'Congratulations! {company} has offered you the "{job}" role.'
    elif status == 'rejected':
        title, message = 'Application update', f'Your application for "{job}" at {company} was not successful.'
        if application.rejection_reason:
            message += f'\n\nFeedback: {application.rejection_reason}'
    else:
        return

    notify(application.candidate.user, title, message, link=reverse('dashboard-page'))


def notify_new_application(application):
    """Tell the company someone applied."""
    job = application.job
    name = application.candidate.user.get_full_name() or application.candidate.username
    notify(job.company.user, 'New application', f'{name} applied for "{job.title}".',
           link=reverse('dashboard-job-applications', args=[job.job_id]))
