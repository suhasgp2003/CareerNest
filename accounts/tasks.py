import os
from datetime import timedelta
from celery import shared_task
from django.db.models import Q
from django.utils import timezone
from twilio.rest import Client

from core.emails import RETRYABLE_EMAIL_ERRORS, send_email
from .models import User

# A code that never arrives means the user can't sign up, so retry quickly (1s, 2s, 4s) if delivery fails
@shared_task(autoretry_for=RETRYABLE_EMAIL_ERRORS, retry_backoff=True, max_retries=3)
def send_email_otp(otp, to_email):
    send_email(to_email, 'Your CareerNest verification code',
               f'Your verification code is {otp}. It expires in 3 minutes. Do not share it with anyone.')

@shared_task
def send_sms(otp, to_no):
    if not os.getenv('TWILIO_SID'):              # dev fallback: no Twilio configured
        print(f'[DEV] SMS OTP for {to_no}: {otp}')
        return
    Client(os.getenv('TWILIO_SID'), os.getenv('TWILIO_AUTH')).messages.create(
        body=f'Your OTP is {otp}.', from_=os.getenv('FROM_NO'), to=to_no.replace(' ', ''))

@shared_task
def delete_user(email, phone_no):
    user = User.objects.filter(email=email, phone_no=phone_no).first()
    if not user:
        return
    if user.user_type == 'candidate' and not user.candidate.is_verified:
        user.delete()
    elif user.user_type == 'company' and not user.company.otp_verified:
        user.delete()

@shared_task
def cleanup_unverified_accounts():
    """Nightly safety net (Celery Beat). Sign-up already schedules delete_user() 10 minutes later,
    but a one-off task can be lost (Redis cleared, worker down). This sweep catches whatever was missed."""
    cutoff = timezone.now() - timedelta(days=1)
    stale = (User.objects
             .filter(created_at__lt=cutoff, is_staff=False, is_superuser=False)   # never touch admins
             .filter(Q(user_type='candidate', candidate__is_verified=False)
                     | Q(user_type='company', company__otp_verified=False)
                     | Q(user_type='candidate', candidate__isnull=True)          # half-created sign-ups
                     | Q(user_type='company', company__isnull=True)))
    count = stale.count()
    stale.delete()                     # CASCADE also removes their Candidate / Company rows
    return f'Deleted {count} unverified account(s)'
