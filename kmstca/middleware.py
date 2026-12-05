from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.utils import translation
from django_minify_html.middleware import MinifyHtmlMiddleware

from kmstca.access import can_access_cms_admin, can_access_government_admin


class WebsiteMinifyHtmlMiddleware(MinifyHtmlMiddleware):
    # Vanilla styles text inputs via [type=text], so the attribute must survive.
    minify_args = {
        **MinifyHtmlMiddleware.minify_args,
        "keep_input_type_text_attr": True,
    }

    def should_minify(self, request: HttpRequest, response: HttpResponse) -> bool:
        admin_prefixes = (
            f"/{settings.CMS_ADMIN_PATH}/",
            f"/{settings.GOV_ADMIN_PATH}/",
        )
        return super().should_minify(request, response) and not request.path.startswith(
            admin_prefixes
        )


class AdminLanguageMiddleware:
    """Serve both admin portals in English.

    The public site's language is Oderian (LANGUAGE_CODE), but the CMS and
    government admin portals are staff tools and stay in English. The override
    wraps the whole response, including template rendering, and is undone
    afterwards so it never leaks into other requests on the same thread.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.prefixes = (f"/{settings.CMS_ADMIN_PATH}/", f"/{settings.GOV_ADMIN_PATH}/")

    def __call__(self, request: HttpRequest):
        if request.path_info.startswith(self.prefixes):
            with translation.override("en"):
                return self.get_response(request)
        return self.get_response(request)


class AdminPortalGuardMiddleware:
    """Hide the admin portals from signed-in users who may not use them.

    Each portal enforces its own permissions too; this is defence in depth. A
    signed-in citizen gets a 404 for anything under either admin prefix, so the
    portals don't even reveal that they exist. Anonymous visitors still reach the
    portals' own login pages.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.guards = [
            (f"/{settings.CMS_ADMIN_PATH}/", can_access_cms_admin),
            (f"/{settings.GOV_ADMIN_PATH}/", can_access_government_admin),
            # Wagtail's own user editor (hidden from its menu) can set passwords
            # and emails. Accounts are managed in the government admin, where
            # that is superuser-only; keep this route superuser-only too.
            (
                f"/{settings.CMS_ADMIN_PATH}/users/",
                lambda user: user.is_active and user.is_superuser,
            ),
        ]

    def __call__(self, request: HttpRequest):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            for prefix, allowed in self.guards:
                if request.path_info.startswith(prefix) and not allowed(user):
                    raise Http404
        return self.get_response(request)
