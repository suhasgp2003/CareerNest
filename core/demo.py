"""The public demo: shared accounts that visitors (recruiters) can log in with.

`python manage.py seed_demo` creates them. Every demo and sample address uses the reserved
`.test` domain, which can never receive mail, so core/emails.py skips emailing them.
"""
from django.conf import settings

DEMO_DOMAIN = 'careernest.test'
DEMO_CANDIDATE_EMAIL = f'candidate@{DEMO_DOMAIN}'
DEMO_COMPANY_EMAIL = f'company@{DEMO_DOMAIN}'


def demo_accounts():
    """What the login page shows (only when DEMO_MODE is on)."""
    if not settings.DEMO_MODE:
        return []
    return [
        {'label': 'Candidate', 'icon': 'fa-user', 'email': DEMO_CANDIDATE_EMAIL},
        {'label': 'Company', 'icon': 'fa-building', 'email': DEMO_COMPANY_EMAIL},
    ]


def is_demo_account(user):
    """Shared demo logins: nobody may change their password, or the next visitor is locked out."""
    return user.is_authenticated and user.email.endswith(f'@{DEMO_DOMAIN}')
