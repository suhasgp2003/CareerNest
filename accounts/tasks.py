import os, smtplib
from email.message import EmailMessage
from celery import shared_task
from twilio.rest import Client
from .models import User

def _send_mail(to, subject, body):
    msg = EmailMessage()
    msg['From'] = os.getenv('EMAIL')
    msg['To'] = to
    msg['Subject'] = subject
    msg.set_content(body)
    with smtplib.SMTP('smtp.gmail.com', 587) as s:
        s.starttls()
        s.login(os.getenv('EMAIL'), os.getenv('EMAIL_PASSWORD'))
        s.send_message(msg)

@shared_task
def send_email_otp(otp, to_email):
    _send_mail(to_email, 'Email Verification OTP', f'Your OTP is {otp}. Do not share it.')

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