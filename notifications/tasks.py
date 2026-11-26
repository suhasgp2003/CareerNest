import os
import smtplib

from celery import shared_task

from accounts.tasks import _send_mail


# autoretry: if Gmail has a hiccup, Celery tries again (after 1s, 2s, 4s…) instead of losing the email
@shared_task(autoretry_for=(smtplib.SMTPException, OSError), retry_backoff=True, max_retries=3)
def send_notification_email(to_email, title, message):
    if not os.getenv('EMAIL_PASSWORD'):                  # dev fallback: no Gmail configured
        print(f'[DEV] Notification email to {to_email}: {title}')
        return
    _send_mail(to_email, f'CareerNest: {title}', f'{message}\n\nOpen CareerNest to see the details.')
