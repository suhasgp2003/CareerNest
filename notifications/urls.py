from django.urls import path

from . import views

urlpatterns = [
    path('<int:page_no>/', views.NotificationList.as_view(), name='notifications-page'),
    path('mark-all-read/', views.MarkAllRead.as_view(), name='notifications-mark-all-read'),
]
