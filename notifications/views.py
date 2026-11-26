from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views import View


class NotificationList(LoginRequiredMixin, View):
    def get(self, request, page_no):
        # Every query starts from request.user, so nobody can see someone else's notifications
        page = Paginator(request.user.notifications.all(), 20).get_page(page_no)
        unread_ids = [n.pk for n in page if not n.is_read]

        response = render(request, 'notifications/notification_list.html', {
            'page': page,
            'notifications': page.object_list,
            'page_range': page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
        })
        # Render first (so new ones still show as "new" this time), then mark them read
        request.user.notifications.filter(pk__in=unread_ids).update(is_read=True)
        return response


class MarkAllRead(LoginRequiredMixin, View):
    def post(self, request):
        n = request.user.notifications.filter(is_read=False).update(is_read=True)
        messages.success(request, f'Marked {n} notification{"s" if n != 1 else ""} as read.')
        return redirect('notifications-page', page_no=1)
