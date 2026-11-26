from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from accounts.mixins import CandidateRequiredMixin, CompanyRequiredMixin
from applications.models import STATUS_CHOICES, Application
from applications.notifications import notify_status_change
from jobs.models import Job

from .forms import InterviewForm

TABS = ['all'] + [value for value, _ in STATUS_CHOICES]      # all, applied, shortlisted, ...


# ======================= Candidate =======================
class CandidateApplications(CandidateRequiredMixin, View):
    def get(self, request):
        applications = (Application.objects
                        .filter(candidate=request.user.candidate)
                        .select_related('job', 'job__company')
                        .order_by('-applied_at'))
        # One query that counts several things at once ("conditional aggregation")
        stats = applications.aggregate(
            total=Count('pk'),
            interviews=Count('pk', filter=Q(status='interview_scheduled')),
            offers=Count('pk', filter=Q(status='offered')),
        )
        return render(request, 'dashboards/candidate_applications.html',
                      {'applications': applications, 'stats': stats})


class CandidateProfile(CandidateRequiredMixin, View):
    def get(self, request):
        return render(request, 'dashboards/candidate_profile.html', {'candidate': request.user.candidate})


# ======================= Company =======================
class CompanyJobs(CompanyRequiredMixin, View):
    def get(self, request, page_no):
        jobs = (Job.objects.filter(company=request.user.company)
                .annotate(                                     # adds job.applicant_count, job.new_count
                    applicant_count=Count('application'),
                    new_count=Count('application', filter=Q(application__status='applied')),
                )
                .order_by('-created_at'))
        page = Paginator(jobs, 6).get_page(page_no)
        return render(request, 'dashboards/company_jobs.html', {
            'page': page,
            'jobs': page.object_list,
            'page_range': page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
        })


class CompanyProfile(CompanyRequiredMixin, View):
    def get(self, request):
        company = request.user.company
        job_stats = company.job_set.aggregate(
            total=Count('pk'), live=Count('pk', filter=Q(status='live')))
        return render(request, 'dashboards/company_profile.html', {'company': company, 'job_stats': job_stats})


def back_to_pipeline(job, tab):
    """Redirect to the job's applications page, keeping the same tab open."""
    tab = tab if tab in TABS else 'all'
    return redirect(f"{reverse('dashboard-job-applications', args=[job.job_id])}?tab={tab}")


class JobApplications(CompanyRequiredMixin, View):
    def get(self, request, job_id):
        job = get_object_or_404(Job, job_id=job_id, company=request.user.company)
        tab = request.GET.get('tab', 'all')
        if tab not in TABS:
            tab = 'all'

        all_apps = job.application_set.select_related('candidate', 'candidate__user').order_by('-applied_at')
        # GROUP BY status: one query gives {'applied': 4, 'shortlisted': 2, ...} for the tab counters.
        # .order_by() clears the ordering first: Django adds ordering fields to GROUP BY,
        # so with '-applied_at' still there every application would become its own group.
        counts = {row['status']: row['n']
                  for row in all_apps.order_by().values('status').annotate(n=Count('pk'))}
        counts['all'] = sum(counts.values())

        applications = list(all_apps if tab == 'all' else all_apps.filter(status=tab))
        for application in applications:
            if application.can_schedule_interview():
                # One form per card. auto_id gives each card's inputs unique HTML ids,
                # and instance= pre-fills the current date when rescheduling.
                application.interview_form = InterviewForm(
                    instance=application, auto_id=f'id_{application.pk}_%s')

        return render(request, 'dashboards/job_applications.html', {
            'job': job,
            'tab': tab,
            'tabs': [(value, label, counts.get(value, 0)) for value, label in [('all', 'All')] + STATUS_CHOICES],
            'applications': applications,
            'can_reject_all': tab in RejectAll.REJECTABLE and counts.get(tab, 0) > 0,
        })


def display_name(application):
    user = application.candidate.user
    return user.get_full_name() or application.candidate.username


def get_company_application(request, application_id):
    # job__company=... → a company can only touch applications for its own jobs
    return get_object_or_404(Application.objects.select_related('job', 'candidate__user'),
                             application_id=application_id, job__company=request.user.company)


class UpdateApplicationStatus(CompanyRequiredMixin, View):
    def post(self, request, application_id):
        application = get_company_application(request, application_id)
        new_status = request.POST.get('status')

        if new_status not in application.allowed_next_statuses():
            messages.error(request, 'That status change is not allowed.')
        else:
            application.status = new_status
            if new_status == 'rejected':
                application.rejection_reason = request.POST.get('rejection_reason', '').strip() or None
            # auto_now fields like updated_at must be listed in update_fields to be saved
            application.save(update_fields=['status', 'rejection_reason', 'updated_at'])
            messages.success(request, f'{display_name(application)} is now “{application.get_status_display()}”.')
            notify_status_change(application)

        return back_to_pipeline(application.job, request.POST.get('tab'))


class ScheduleInterview(CompanyRequiredMixin, View):
    def post(self, request, application_id):
        application = get_company_application(request, application_id)
        if not application.can_schedule_interview():
            messages.error(request, 'An interview can’t be scheduled at this stage.')
            return back_to_pipeline(application.job, request.POST.get('tab'))

        form = InterviewForm(request.POST, instance=application)
        if form.is_valid():
            application = form.save(commit=False)
            application.status = 'interview_scheduled'
            application.save()
            messages.success(request, f'Interview scheduled with {display_name(application)}.')
            notify_status_change(application)
        else:
            errors = '; '.join(error for field_errors in form.errors.values() for error in field_errors)
            messages.error(request, f'Interview not scheduled: {errors}')
        return back_to_pipeline(application.job, request.POST.get('tab'))


class RejectAll(CompanyRequiredMixin, View):
    REJECTABLE = ['applied', 'shortlisted', 'interview_scheduled', 'interviewed']

    def post(self, request, job_id):
        job = get_object_or_404(Job, job_id=job_id, company=request.user.company)
        status = request.POST.get('status')
        if status not in self.REJECTABLE:
            messages.error(request, 'Those applications can’t be rejected in bulk.')
        else:
            reason = request.POST.get('rejection_reason', '').strip() or None
            # .update() gives back only a count, not the objects, so grab the list to notify first
            to_reject = list(job.application_set.filter(status=status)
                             .select_related('candidate__user', 'job__company'))
            # .update() runs ONE SQL query for all rows, but it skips save(),
            # so auto_now isn't applied: set updated_at yourself.
            n = job.application_set.filter(status=status).update(
                status='rejected', rejection_reason=reason, updated_at=timezone.now())
            for application in to_reject:
                application.status, application.rejection_reason = 'rejected', reason
                notify_status_change(application)
            messages.success(request, f'Rejected {n} application{"s" if n != 1 else ""}.')
        return back_to_pipeline(job, status)
