from django.shortcuts import render
from django.views import View

from jobs.models import Job


class HomePageView(View):
    def get(self, request):
        jobs = Job.objects.filter(status='live').select_related('company').order_by('-created_at')[:8]
        return render(request, 'core/home.html', {'jobs': jobs})