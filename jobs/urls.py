from django.urls import path

from . import views

urlpatterns = [
    path('post-job/', views.CreateJob.as_view(), name='post-job-page'),
    path('browse-jobs/<int:page_no>/', views.BrowseJobs.as_view(), name='browse-jobs-page'),
    path('search/<int:page_no>/', views.SearchJobs.as_view(), name='search-jobs'),
    path('job-details/<uuid:job_id>/', views.JobDetails.as_view(), name='job-details-page'),
    path('edit-job/<uuid:job_id>/', views.EditJob.as_view(), name='edit-job-page'),
]