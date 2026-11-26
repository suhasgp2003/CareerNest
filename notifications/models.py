import uuid

from django.conf import settings
from django.db import models


class Notification(models.Model):
    notification_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # settings.AUTH_USER_MODEL is the recommended way to point at the user model from other apps
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=100)
    message = models.TextField(blank=True)
    link = models.CharField(max_length=200, blank=True)     # page to open when clicked
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']                           # newest first, everywhere
        indexes = [models.Index(fields=['user', 'is_read'])] # the unread count runs on every page

    def __str__(self):
        return f'{self.user} · {self.title}'
