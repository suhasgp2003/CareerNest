from django.urls import path

from . import views

# Mounted at /profile/ in CareerNest/urls.py.
# No clashes: /profile/company/ (1 segment) is a candidate called "company",
# /profile/company/acme/ (2 segments) is a company page.
urlpatterns = [
    path('browse/companies/<int:page_no>/', views.BrowseCompanies.as_view(), name='browse-companies-page'),
    path('browse/candidates/<int:page_no>/', views.BrowseCandidates.as_view(), name='browse-candidates-page'),
    path('company/<slug:username>/', views.CompanyPublicProfile.as_view(), name='company-public-profile-page'),
    path('<slug:username>/', views.CandidatePublicProfile.as_view(), name='candidate-public-profile-page'),
]
