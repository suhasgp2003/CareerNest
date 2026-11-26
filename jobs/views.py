from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from accounts.mixins import ApprovedCompanyRequiredMixin
from applications.forms import ApplyForm
from applications.models import Application
from applications.notifications import notify_new_application

from .forms import JobForm
from .models import Job


class CreateJob(ApprovedCompanyRequiredMixin, View):
    def get(self, request):
        return render(request, 'jobs/post_job.html', {'form': JobForm()})

    def post(self, request):
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.company = request.user.company        # never trust the browser for this
            job.save()
            messages.success(request, 'Your job is live!')
            return redirect('job-details-page', job_id=job.job_id)
        return render(request, 'jobs/post_job.html', {'form': form})


class EditJob(ApprovedCompanyRequiredMixin, View):
    def get_job(self, request, job_id):
        # company=... in the lookup: another company's job gives 404, so you can't edit it
        return get_object_or_404(Job, job_id=job_id, company=request.user.company)

    def get(self, request, job_id):
        job = self.get_job(request, job_id)
        return render(request, 'jobs/post_job.html', {'form': JobForm(instance=job), 'job': job})

    def post(self, request, job_id):
        job = self.get_job(request, job_id)
        form = JobForm(request.POST, instance=job)    # instance= → update this row, don't create a new one
        if form.is_valid():
            form.save()
            messages.success(request, 'Job updated.')
            return redirect('job-details-page', job_id=job.job_id)
        return render(request, 'jobs/post_job.html', {'form': form, 'job': job})


class BrowseJobs(View):
    def get(self, request, page_no):
        jobs = (Job.objects.filter(status='live')
                .select_related('company')            # fetch each job's company in the same query
                .order_by('-created_at'))
        page = Paginator(jobs, 8).get_page(page_no)   # 8 per page; bad page numbers fall back safely
        return render(request, 'jobs/browse_jobs.html', {
            'page': page,
            'jobs': page.object_list,
            # e.g. 1 2 … 7 8 9 … 20 instead of every page number
            'page_range': page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
            'pagination_url': 'browse-jobs-page',
        })


class SearchJobs(View):
    """Full-text search over live jobs. ?keyword=... and/or ?location=... (both optional).
    ?query=... is accepted too, because the "Popular: Python · Django" links use it."""

    def get(self, request, page_no):
        keyword = (request.GET.get('keyword') or request.GET.get('query') or '').strip()[:100]
        location = request.GET.get('location', '').strip()[:100]
        if not keyword and not location:
            return redirect('browse-jobs-page', page_no=1)        # nothing to search for

        jobs = Job.objects.filter(status='live').select_related('company')

        if keyword:
            # Weights: a match in the title (A) ranks above skills/company (B) and the description (C)
            vector = (SearchVector('title', weight='A')
                      + SearchVector('skills', 'company__company_display_name', weight='B')
                      + SearchVector('job_description', 'requirements', weight='C'))
            # websearch understands what people type into search boxes: "exact phrase", -exclude, OR
            query = SearchQuery(keyword, search_type='websearch')
            jobs = (jobs.annotate(search=vector, rank=SearchRank(vector, query))
                    # search=query is PostgreSQL's real match test (vector @@ query): it understands
                    # whole words ("developers" ~ "developer") and exclusions like -intern.
                    # (rank only SCORES relevance, it doesn't check the match, so it's used just for ordering.)
                    # icontains on the title also catches half-typed words like "pyth".
                    .filter(Q(search=query) | Q(title__icontains=keyword))
                    .order_by('-rank', '-created_at'))
        else:
            jobs = jobs.order_by('-created_at')

        if location:
            jobs = jobs.filter(location__icontains=location)      # "pune" matches "Pune, India"

        page = Paginator(jobs, 8).get_page(page_no)
        filters = {'keyword': keyword, 'location': location}
        return render(request, 'jobs/browse_jobs.html', {
            'page': page,
            'jobs': page.object_list,
            'page_range': page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
            'pagination_url': 'search-jobs',
            'querystring': urlencode({k: v for k, v in filters.items() if v}),   # keeps the search on page 2, 3…
            'is_search': True,
            'keyword': keyword,
            'location': location,
        })


class JobDetails(View):
    template_name = 'jobs/job_details.html'

    def context(self, request, job, apply_form=None):
        user = request.user
        application = None
        if user.is_authenticated and user.user_type == 'candidate':
            application = Application.objects.filter(candidate=user.candidate, job=job).first()
        return {
            'job': job,
            'is_owner': user.is_authenticated and user.user_type == 'company' and job.company == user.company,
            'application': application,                 # None = hasn't applied yet
            'accepting': job.is_accepting_applications(),
            'apply_form': apply_form or ApplyForm(),
        }

    def get(self, request, job_id):
        job = get_object_or_404(Job.objects.select_related('company'), job_id=job_id)
        return render(request, self.template_name, self.context(request, job))

    def post(self, request, job_id):
        job = get_object_or_404(Job.objects.select_related('company'), job_id=job_id)
        user = request.user

        # 1. Must be logged in: send to login, then come back here
        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path())

        # 2. Must be a candidate
        if user.user_type != 'candidate':
            messages.error(request, 'Only candidate accounts can apply for jobs.')
            return redirect('job-details-page', job_id=job.job_id)

        # 3. Job must still be open
        if not job.is_accepting_applications():
            messages.error(request, 'This job is no longer accepting applications.')
            return redirect('job-details-page', job_id=job.job_id)

        # 4. Must have a resume
        if not user.candidate.resume:
            messages.error(request, 'Please add your resume to your profile before applying.')
            return redirect('job-details-page', job_id=job.job_id)

        form = ApplyForm(request.POST)
        if form.is_valid():
            application = form.save(commit=False)
            application.candidate = user.candidate
            application.job = job
            try:
                with transaction.atomic():
                    application.save()
            except IntegrityError:
                # The UniqueConstraint(candidate, job) stopped a second application
                messages.info(request, 'You have already applied for this job.')
            else:
                notify_new_application(application)
                messages.success(request, 'Application sent! You can follow its progress in your dashboard.')
            return redirect('job-details-page', job_id=job.job_id)

        return render(request, self.template_name, self.context(request, job, form))