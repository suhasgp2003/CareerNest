"""One place that sends every CareerNest email.

Which service actually delivers it is decided in settings.py (MAILERS):
Brevo's HTTPS API on the server, Gmail SMTP on your PC, or the terminal if neither is set up.
This code doesn't care which one: Django's EmailMessage works the same with all of them.
"""
import logging
import smtplib

from anymail.exceptions import AnymailAPIError
from django.core.mail import EmailMessage

logger = logging.getLogger(__name__)

# Problems that are usually temporary, so a Celery task should try again:
# SMTP hiccups, network trouble (OSError), or the email API being briefly unavailable.
RETRYABLE_EMAIL_ERRORS = (smtplib.SMTPException, OSError, AnymailAPIError)

# Reserved domains that can never receive mail (RFC 2606). The demo accounts and sample
# data use them, so we skip sending instead of bouncing emails and hurting our sender reputation.
UNDELIVERABLE_DOMAINS = ('.test', '.example', '.invalid', '.localhost')


def send_email(to, subject, body, reply_to=None):
    if not to or to.lower().endswith(UNDELIVERABLE_DOMAINS):
        logger.info('Skipped email to %s (undeliverable address): %s', to, subject)
        return
    EmailMessage(
        subject=subject,
        body=body,
        to=[to],                          # from_email left out = settings.DEFAULT_FROM_EMAIL
        reply_to=[reply_to] if reply_to else None,
    ).send()
