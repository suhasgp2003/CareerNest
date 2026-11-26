from django.urls import path

from . import views

urlpatterns = [
    # Candidate
    path('manage-applications/', views.CandidateApplications.as_view(), name='dashboard-page'),
    path('profile/', views.CandidateProfile.as_view(), name='candidate-dashboard-profile'),

    # Company
    path('company/manage-jobs/<int:page_no>/', views.CompanyJobs.as_view(), name='company-dashboard-manage-jobs'),
    path('company/profile/', views.CompanyProfile.as_view(), name='company-dashboard-profile'),
    path('company/job-applications/<uuid:job_id>/', views.JobApplications.as_view(), name='dashboard-job-applications'),
    path('company/job-applications/<uuid:job_id>/reject-all/', views.RejectAll.as_view(), name='reject-all'),
    path('company/applications/<uuid:application_id>/status/', views.UpdateApplicationStatus.as_view(),
         name='update-application-status'),
    path('company/applications/<uuid:application_id>/interview/', views.ScheduleInterview.as_view(),
         name='schedule-interview'),
]
