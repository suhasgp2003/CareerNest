from celery import shared_task

from core.emails import RETRYABLE_EMAIL_ERRORS, send_email


# autoretry: if the email service has a hiccup, Celery tries again (after 1s, 2s, 4s…) instead of losing the email
@shared_task(autoretry_for=RETRYABLE_EMAIL_ERRORS, retry_backoff=True, max_retries=3)
def send_notification_email(to_email, title, message):
    send_email(to_email, f'CareerNest: {title}', f'{message}\n\nOpen CareerNest to see the details.')
