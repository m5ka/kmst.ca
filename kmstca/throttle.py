"""Failure-counting throttles backed by the Django cache.

These slow down online guessing of passwords and registration codes.

- Every password login, on any login page, goes through
  kmstca.auth.ThrottledModelBackend, which limits failures per account and per
  client IP.
- Mēn Samitis sign-in additionally limits failures per citizen ID typed, whether
  or not that ID exists, so the "too many attempts" message can't be used to
  discover which IDs have accounts.
- Registration codes carry ~78 bits of entropy and are also capped by a durable
  per-code failure counter in the database; these throttles are a second line.
"""

import hashlib
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str:
    """The client IP address.

    Behind a reverse proxy, set ``KMSTCA_CLIENT_IP_HEADER`` (e.g.
    ``HTTP_X_FORWARDED_FOR``) so that the address appended by the trusted proxy
    (the right-most entry) is used rather than the proxy's own address.
    """
    header = settings.CLIENT_IP_HEADER
    if header and (value := request.META.get(header)):
        return value.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR", "")


@dataclass(frozen=True)
class Throttle:
    scope: str
    limit: int
    window: int  # seconds

    def _key(self, identifier: str) -> str:
        digest = hashlib.sha256(identifier.encode()).hexdigest()
        return f"throttle:{self.scope}:{digest}"

    def is_blocked(self, identifier: str) -> bool:
        return cache.get(self._key(identifier), 0) >= self.limit

    def record_failure(self, identifier: str) -> None:
        key = self._key(identifier)
        if not cache.add(key, 1, self.window):
            try:
                cache.incr(key)
            except ValueError:  # expired between add and incr
                cache.add(key, 1, self.window)

    def reset(self, identifier: str) -> None:
        cache.delete(self._key(identifier))


LOGIN_BY_IP = Throttle("login-ip", limit=30, window=15 * 60)
LOGIN_BY_ACCOUNT = Throttle("login-account", limit=8, window=15 * 60)
LOGIN_BY_CITIZEN_ID = Throttle("login-citizen-id", limit=8, window=15 * 60)
REGISTER_BY_IP = Throttle("register-ip", limit=15, window=60 * 60)
REGISTER_BY_CITIZEN = Throttle("register-citizen", limit=5, window=60 * 60)
