from django.urls import path

from . import views

urlpatterns = [
    path('', views.HomePageView.as_view(), name='home-page'),
    path('about/', views.About.as_view(), name='about-page'),
    path('contact/', views.ContactUs.as_view(), name='contact-us-page'),
    path('settings/', views.AccountSettings.as_view(), name='settings-page'),
    path('settings/password/', views.ChangePassword.as_view(), name='change-password-page'),
]
