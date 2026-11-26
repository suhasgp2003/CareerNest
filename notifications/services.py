from django.db import transaction

from .models import Notification
from .tasks import send_notification_email


def notify(user, title, message='', link='', email=True):
    """Save the notification now, and email it in the background."""
    notification = Notification.objects.create(user=user, title=title, message=message, link=link)
    if email:
        # on_commit: only queue the email once the database change is really saved.
        # If the surrounding transaction fails, no email is sent about something that didn't happen.
        transaction.on_commit(lambda: send_notification_email.delay(user.email, title, message))
    return notification
