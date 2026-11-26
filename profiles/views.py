from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views import View

from accounts.models import EXPERIENCE_CHOICES, Candidate, Company


def paginate(queryset, page_no, per_page):
    page = Paginator(queryset, per_page).get_page(page_no)
    return page, page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1)


def text_filter(queryset, text, fields):
    """Every word must appear in at least one of the fields.
    "asha python" -> (first_name~asha OR skills~asha OR ...) AND (first_name~python OR skills~python OR ...)"""
    for word in text.split()[:5]:                      # max 5 words keeps the query small
        any_field = Q()
        for field in fields:
            any_field |= Q(**{f'{field}__icontains': word})   # builds e.g. Q(skills__icontains='python')
        queryset = queryset.filter(any_field)
    return queryset


# ======================= Browse =======================
class BrowseCompanies(View):
    def get(self, request, page_no):
        q = request.GET.get('q', '').strip()[:100]
        location = request.GET.get('location', '').strip()

        companies = (Company.objects.filter(is_verified=True)          # only admin-approved companies
                     .annotate(live_jobs=Count('job', filter=Q(job__status='live')))
                     .order_by('-live_jobs', 'company_display_name'))  # companies that are hiring come first
        if q:
            companies = text_filter(companies, q, ['company_display_name', 'company_username', 'description'])
        if location:
            companies = companies.filter(location__icontains=location)   # "pune" matches "Pune, India"

        page, page_range = paginate(companies, page_no, 12)
        filters = {'q': q, 'location': location}
        return render(request, 'profiles/browse_companies.html', {
            'page': page, 'companies': page.object_list, 'page_range': page_range,
            'q': q, 'location': location,
            # keeps the filters in the URL when you click page 2, 3, ...
            'querystring': urlencode({k: v for k, v in filters.items() if v}),
        })


class BrowseCandidates(View):
    def get(self, request, page_no):
        q = request.GET.get('q', '').strip()[:100]
        location = request.GET.get('location', '').strip()
        exp = request.GET.get('exp', '')
        if exp not in dict(EXPERIENCE_CHOICES):                # ignore anything that isn't a real choice
            exp = ''

        candidates = (Candidate.objects.filter(is_verified=True)
                      .select_related('user')
                      .order_by('-user__created_at'))
        if q:
            candidates = text_filter(candidates, q, [
                'user__first_name', 'user__last_name', 'username', 'job_title', 'skills'])
        if location:
            candidates = candidates.filter(location__icontains=location)
        if exp:
            candidates = candidates.filter(experience_level=exp)

        page, page_range = paginate(candidates, page_no, 12)
        filters = {'q': q, 'location': location, 'exp': exp}
        return render(request, 'profiles/browse_candidates.html', {
            'page': page, 'candidates': page.object_list, 'page_range': page_range,
            'q': q, 'location': location, 'exp': exp, 'experience_choices': EXPERIENCE_CHOICES,
            'querystring': urlencode({k: v for k, v in filters.items() if v}),
        })


# ======================= Public profiles =======================
class CompanyPublicProfile(View):
    def get(self, request, username):
        company = get_object_or_404(Company.objects.select_related('user'), company_username=username)
        is_owner = request.user.is_authenticated and request.user == company.user
        if not company.is_verified and not is_owner:          # unapproved: only the owner may preview
            raise Http404

        jobs = company.job_set.order_by('-created_at')
        return render(request, 'profiles/company_public_profile.html', {
            'company': company,
            'is_owner': is_owner,
            'live_jobs': jobs.filter(status='live').select_related('company'),
            'past_jobs': jobs.exclude(status='live'),
        })


class CandidatePublicProfile(View):
    def get(self, request, username):
        candidate = get_object_or_404(Candidate.objects.select_related('user'), username=username)
        user = request.user
        is_self = user.is_authenticated and user == candidate.user
        if not candidate.is_verified and not is_self:
            raise Http404

        return render(request, 'profiles/candidate_public_profile.html', {
            'candidate': candidate,
            'is_self': is_self,
            # Email, phone and resume: only companies (who may hire) and the candidate themselves
            'can_see_contact': is_self or (user.is_authenticated and user.user_type == 'company'),
        })
