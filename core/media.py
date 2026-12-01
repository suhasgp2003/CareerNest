"""Serves uploaded files (/media/...) in development AND production.

Django's `static()` helper only works with DEBUG=True: it assumes a web server like Nginx
serves uploads in production. Railway has no Nginx, so this view does it, and it also checks
WHO may open a file:

- profile_pictures/ are public (they appear on job cards and profiles anyway)
- resumes/ follow the same rule as the profile page: only the candidate themselves,
  companies (who may hire them) and staff. A guessed URL is not enough.
"""
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import Http404
from django.views.static import serve

PRIVATE_FOLDER = 'resumes/'


def can_open_resume(user, path):
    if user.is_staff or user.user_type == 'company':
        return True
    candidate = getattr(user, 'candidate', None) if user.user_type == 'candidate' else None
    return candidate is not None and candidate.resume.name == path      # their own resume only


def serve_media(request, path):
    if path.startswith(PRIVATE_FOLDER):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())          # log in, then come back here
        if not can_open_resume(request.user, path):
            raise Http404                                               # don't reveal the file exists

    # serve() blocks "../" tricks, sets Content-Type and handles If-Modified-Since
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    # Resumes must not be stored by shared caches (proxies); pictures can be
    response['Cache-Control'] = 'private, max-age=0' if path.startswith(PRIVATE_FOLDER) else 'public, max-age=86400'
    return response
