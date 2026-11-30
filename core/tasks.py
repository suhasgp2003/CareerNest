import logging
import os

from celery import shared_task

from .emails import RETRYABLE_EMAIL_ERRORS, send_email

logger = logging.getLogger(__name__)


@shared_task
def ping():
    print("celery works")


@shared_task(autoretry_for=RETRYABLE_EMAIL_ERRORS, retry_backoff=True, max_retries=3)
def send_contact_email(name, email, subject, message):
    """Email a Contact Us message to the site owner (PERSONAL_EMAIL)."""
    owner = os.getenv('PERSONAL_EMAIL')
    if not owner:
        logger.warning('PERSONAL_EMAIL is not set, so a contact message from %s was not delivered', email)
        return
    send_email(
        owner,
        f'[CareerNest contact] {subject}',
        f'From: {name} <{email}>\n\n{message}',
        reply_to=email,                    # pressing "Reply" in your inbox answers the visitor
    )
