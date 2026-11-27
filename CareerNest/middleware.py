"""Rate limiting with a Redis sliding window.

For every request we keep a Redis *sorted set* of recent request timestamps per visitor:
drop the ones older than the window, add this one, count what's left. More than the limit -> 429.

Limits live in settings.RATE_LIMITS, so you can tune them without touching this file.
"""
import logging
import math
import time
import uuid

from django.conf import settings
from django.shortcuts import render
from django_redis import get_redis_connection
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class RateLimitMiddleware:
    def __init__(self, get_response):
        # __init__ runs ONCE when the server starts; __call__ runs for EVERY request
        self.get_response = get_response
        self.limits = settings.RATE_LIMITS
        self.auth_paths = set(self.limits['auth']['paths'])
        # Files aren't "requests" a person makes on purpose: a page with 12 avatars shouldn't count 13 times.
        # /favicon.ico: browsers fetch it automatically with every page, so it would double-count visits.
        self.exempt_prefixes = ('/' + settings.STATIC_URL.lstrip('/'), settings.MEDIA_URL, '/favicon.ico')
        self._redis = None

    @property
    def redis(self):
        # Connect lazily: only when the first request needs it (the original connected at import time)
        if self._redis is None:
            self._redis = get_redis_connection('default')
        return self._redis

    def __call__(self, request):
        if request.path.startswith(self.exempt_prefixes):
            return self.get_response(request)

        tier, visitor = self.classify(request)
        rule = self.limits[tier]
        try:
            count, retry_after = self.hit(f'ratelimit:{tier}:{visitor}', rule['limit'], rule['window'])
        except RedisError:
            # Fail OPEN: if Redis is down, let people use the site rather than crash every page
            logger.warning('Rate limiter skipped because Redis is unavailable', exc_info=True)
            return self.get_response(request)

        if count > rule['limit']:
            response = render(request, '429.html', {'retry_after': retry_after}, status=429)
            response['Retry-After'] = str(retry_after)     # standard header: "try again in N seconds"
            return response

        return self.get_response(request)

    def classify(self, request):
        """Which limit applies, and who is 'one visitor'."""
        ip = request.META.get('REMOTE_ADDR', 'unknown')
        # Logging in / signing up / OTP: strict, and always per IP (anyone can make more accounts).
        # Only POSTs count here: opening the login page isn't an attempt.
        if request.method == 'POST' and request.path in self.auth_paths:
            return 'auth', f'ip:{ip}'
        if request.user.is_authenticated:             # needs AuthenticationMiddleware to run first
            return 'default', f'user:{request.user.pk}'
        return 'default', f'ip:{ip}'

    def hit(self, key, limit, window):
        """Record this request and return (requests in the window, seconds until allowed again)."""
        now = time.time()
        pipe = self.redis.pipeline()                       # 4 commands in ONE round trip to Redis
        pipe.zremrangebyscore(key, 0, now - window)        # 1. forget requests older than the window
        pipe.zadd(key, {f'{now}:{uuid.uuid4().hex[:8]}': now})   # 2. record this one (unique member)
        pipe.zcard(key)                                    # 3. how many are left in the window?
        pipe.expire(key, window + 1)                       # 4. idle visitors' keys delete themselves
        _, _, count, _ = pipe.execute()

        retry_after = 0
        if count > limit:
            # The next request is allowed once enough old ones have slid out of the window:
            # that's when the entry at position (count - limit) expires.
            entry = self.redis.zrange(key, count - limit, count - limit, withscores=True)
            retry_after = max(1, math.ceil(entry[0][1] + window - now)) if entry else window
        return count, retry_after
