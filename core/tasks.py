import os
import smtplib
from email.message import EmailMessage

from celery import shared_task


@shared_task
def ping():
    print("celery works")


@shared_task(autoretry_for=(smtplib.SMTPException, OSError), retry_backoff=True, max_retries=3)
def send_contact_email(name, email, subject, message):
    """Email a Contact Us message to the site owner (PERSONAL_EMAIL)."""
    if not os.getenv('EMAIL_PASSWORD'):                       # dev fallback: no Gmail configured
        print(f'[DEV] Contact message from {name} <{email}>: {subject}')
        return

    msg = EmailMessage()
    msg['From'] = os.getenv('EMAIL')                          # sent by the site's Gmail account...
    msg['To'] = os.getenv('PERSONAL_EMAIL')                   # ...to you...
    msg['Reply-To'] = email                                   # ...and "Reply" in Gmail goes to the visitor
    msg['Subject'] = f'[CareerNest contact] {subject}'
    msg.set_content(f'From: {name} <{email}>\n\n{message}')

    with smtplib.SMTP('smtp.gmail.com', 587) as server:
        server.starttls()
        server.login(os.getenv('EMAIL'), os.getenv('EMAIL_PASSWORD'))
        server.send_message(msg)
