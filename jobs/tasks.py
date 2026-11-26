"""Scheduled (Celery Beat) tasks for the job lifecycle. The schedule lives in settings.CELERY_BEAT_SCHEDULE.

Both tasks are *idempotent*: running them twice does no harm, because each one only picks up
jobs that haven't been processed yet (filter on status).
"""
from celery import shared_task
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from applications.notifications import notify_status_change
from notifications.services import notify

from .models import Job

OPEN_STATUSES = ['applied', 'shortlisted', 'interview_scheduled', 'interviewed']
CLOSED_REASON = 'This position has been closed.'


@shared_task
def close_applications():
    """Stage 1: after application_deadline, nobody new can apply (interviews can continue)."""
    today = timezone.localdate()            # "today" in India (CELERY_TIMEZONE / TIME_ZONE)
    jobs = list(Job.objects.filter(status='live', application_deadline__lt=today)
                .select_related('company__user'))

    for job in jobs:
        # One transaction per job: if one fails, the others are still processed
        with transaction.atomic():
            job.status = 'applications_closed'
            job.applications_closed = True
            job.save(update_fields=['status', 'applications_closed', 'updated_at'])
            notify(job.company.user, 'Applications closed',
                   f'The application deadline for "{job.title}" has passed, so no new applications '
                   f'will come in. You can keep reviewing and interviewing the people who applied.',
                   link=reverse('dashboard-job-applications', args=[job.job_id]))

    return f'Closed applications for {len(jobs)} job(s)'


@shared_task
def close_expired_jobs():
    """Stage 2: after terminate_at, the job is closed and every still-open application is rejected."""
    today = timezone.localdate()
    jobs = list(Job.objects.filter(status__in=['live', 'applications_closed'], terminate_at__lt=today)
                .select_related('company__user'))
    rejected_total = 0

    for job in jobs:
        with transaction.atomic():
            open_apps = list(job.application_set.filter(status__in=OPEN_STATUSES)
                             .select_related('candidate__user', 'job__company'))
            for application in open_apps:
                application.status = 'rejected'
                application.rejection_reason = CLOSED_REASON
                application.save(update_fields=['status', 'rejection_reason', 'updated_at'])
                notify_status_change(application)          # tells the candidate, with the reason

            job.status = 'closed'
            job.applications_closed = True
            job.terminated = True
            job.save(update_fields=['status', 'applications_closed', 'terminated', 'updated_at'])
            notify(job.company.user, 'Job closed',
                   f'"{job.title}" reached its closing date and is now closed. '
                   f'{len(open_apps)} open application{"s were" if len(open_apps) != 1 else " was"} '
                   f'automatically rejected.',
                   link=reverse('dashboard-job-applications', args=[job.job_id]))
            rejected_total += len(open_apps)

    return f'Closed {len(jobs)} job(s), rejected {rejected_total} open application(s)'
