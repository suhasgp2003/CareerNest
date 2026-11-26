from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

# LoginRequiredMixin comes first: a logged-out user is sent to login *before*
# test_func() runs (an anonymous user has no user_type, so test_func would crash).


class CandidateRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.user_type == 'candidate'


class CompanyRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.user_type == 'company'


class ApprovedCompanyRequiredMixin(CompanyRequiredMixin):
    """A company that an admin has approved. Needed to post or edit jobs."""
    def test_func(self):
        return super().test_func() and self.request.user.company.is_verified
