from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from citizenship import services
from citizenship.forms import (
    GENERIC_REGISTRATION_ERROR,
    CitizenPasswordChangeForm,
    LoginForm,
    RegistrationForm,
)
from citizenship.models import Citizen
from kmstca.access import can_access_cms_admin, can_access_government_admin
from kmstca.text import text


def _no_citizen_response(request):
    """Signed in, but the account has no citizen record (e.g. a staff account)."""
    user = request.user
    context = {
        "cms_admin_url": reverse("wagtailadmin_home")
        if can_access_cms_admin(user)
        else None,
        "gov_admin_url": reverse("government_admin:index")
        if can_access_government_admin(user)
        else None,
    }
    return render(request, "citizenship/no_citizen.html", context, status=403)


def _inactive_citizen_response(request, citizen):
    return render(
        request, "citizenship/citizen_inactive.html", {"citizen": citizen}, status=403
    )


def citizen_required(view):
    """Require a signed-in user linked to an active citizen.

    Other signed-in users get a screen explaining why, rather than a bare 403.
    """

    @login_required
    def wrapped(request, *args, **kwargs):
        citizen = Citizen.objects.filter(user=request.user).first()
        if citizen is None:
            return _no_citizen_response(request)
        if not citizen.is_active:
            return _inactive_citizen_response(request, citizen)
        request.citizen = citizen
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    wrapped.__doc__ = view.__doc__
    return wrapped


def _safe_next(request) -> str | None:
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return None


@sensitive_post_parameters("password")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated and hasattr(request.user, "citizen"):
        return redirect("citizenship:dashboard")
    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)  # rotates the session key
        return redirect(_safe_next(request) or settings.LOGIN_REDIRECT_URL)
    return render(
        request,
        "citizenship/login.html",
        {
            "form": form,
            "next": _safe_next(request) or "",
            "heading": text("login.title"),
        },
    )


@sensitive_post_parameters("code", "password1", "password2")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        if hasattr(request.user, "citizen"):
            messages.info(request, text("register.already_signed_in"))
        # Non-citizen accounts land on the screen explaining their situation.
        return redirect("citizenship:dashboard")
    form = RegistrationForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        try:
            user = form.save()
        except (services.IdentityNotVerified, services.AccountAlreadyExists):
            form.add_error(None, GENERIC_REGISTRATION_ERROR)
        else:
            login(request, user, backend="kmstca.auth.ThrottledModelBackend")
            messages.success(request, text("register.done"))
            return redirect("citizenship:dashboard")
    return render(
        request,
        "citizenship/register.html",
        {"form": form, "heading": text("register.title")},
    )


@never_cache
@citizen_required
def dashboard_view(request):
    return render(
        request,
        "citizenship/dashboard.html",
        {"citizen": request.citizen, "heading": request.citizen.full_name},
    )


@sensitive_post_parameters()
@csrf_protect
@never_cache
@citizen_required
def password_change_view(request):
    form = CitizenPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        update_session_auth_hash(request, form.user)
        messages.success(request, text("password.changed"))
        return redirect("citizenship:dashboard")
    return render(
        request,
        "citizenship/password_change.html",
        {"form": form, "heading": text("password.change")},
    )


logout_view = auth_views.LogoutView.as_view(next_page="citizenship:login")
