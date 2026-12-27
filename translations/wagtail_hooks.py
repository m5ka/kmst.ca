import functools

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.urls import include, path, re_path, reverse
from rosetta import urls as rosetta_urls
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.utils.urlpatterns import decorate_urlpatterns

from kmstca.access import can_edit_translations
from translations.views import SafeTranslationFormView


def require_translation_access(view):
    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        if not can_edit_translations(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


@hooks.register("register_admin_urls")
def register_translation_urls():
    """Mount Rosetta inside the CMS, which also requires signing in to the CMS."""
    patterns = [
        # Takes the place of Rosetta's own "rosetta-form".
        re_path(
            r"^files/(?P<po_filter>[\w-]+)/(?P<lang_id>[\w\-_\.@]+)/(?P<idx>\d+)/$",
            SafeTranslationFormView.as_view(),
        ),
        *rosetta_urls.urlpatterns,
    ]
    return [
        path(
            "translations/",
            include(decorate_urlpatterns(patterns, require_translation_access)),
        )
    ]


class TranslationsMenuItem(MenuItem):
    def is_shown(self, request):
        return can_edit_translations(request.user)


@hooks.register("register_admin_menu_item")
def register_translations_menu_item():
    url = reverse("rosetta-file-list", kwargs={"po_filter": "project"})
    return TranslationsMenuItem("Translations", url, icon_name="globe", order=900)


@hooks.register("register_permissions")
def register_translation_permissions():
    """Offer the permission in the CMS's group editor."""
    return Permission.objects.filter(
        content_type__app_label="translations", codename="edit_translations"
    )
