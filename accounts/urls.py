from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('login/', views.Login.as_view(), name='login-page'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('register/', views.Register.as_view(), name='register-page'),
    path('register-company/', views.RegisterCompany.as_view(), name='register-company-page'),
    path('verify-otp/', views.VerifyOTP.as_view(), name='verify-otp-page'),
    path('resend-otp/', views.ResendOTP.as_view(), name='resend-otp'),
    path('edit-candidate-profile/', views.EditCandidateProfile.as_view(), name='edit-candidate-profile-page'),
    path('edit-company-profile/', views.EditCompanyProfile.as_view(), name='edit-company-profile-page'),
]
