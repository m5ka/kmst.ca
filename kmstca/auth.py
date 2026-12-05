from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from kmstca import throttle


class ThrottledModelBackend(ModelBackend):
    """Django's username/password backend with failed-attempt limits.

    Every login page (Mēn Samitis, the CMS admin, the government admin and
    Wagtail's front-end login for private pages) authenticates through this
    backend, so all of them share the same limits per account and per IP.

    While a limit is hit, the password is not even checked. Raising
    PermissionDenied stops Django trying any other backend.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if username is None or password is None:
            return None

        account = username.casefold()
        ip = throttle.client_ip(request) if request is not None else ""
        if throttle.LOGIN_BY_ACCOUNT.is_blocked(account) or (
            ip and throttle.LOGIN_BY_IP.is_blocked(ip)
        ):
            raise PermissionDenied

        user = super().authenticate(
            request, username=username, password=password, **kwargs
        )
        if user is None:
            throttle.LOGIN_BY_ACCOUNT.record_failure(account)
            if ip:
                throttle.LOGIN_BY_IP.record_failure(ip)
        else:
            throttle.LOGIN_BY_ACCOUNT.reset(account)
        return user
