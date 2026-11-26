def unread_notifications(request):
    """Adds {{ unread_notifications }} to every template, for the 🔔 badge in the navbar."""
    if request.user.is_authenticated:
        return {'unread_notifications': request.user.notifications.filter(is_read=False).count()}
    return {}
