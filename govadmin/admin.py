"""Accounts (users) in the government admin portal."""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.exceptions import PermissionDenied

from govadmin.sites import government_admin

User = get_user_model()

PRIVILEGE_FIELDS = ("is_staff", "is_superuser", "groups", "user_permissions")
# Anything that lets someone sign in as the account: the password directly, the
# username, or the email address (which receives password-reset links).
CREDENTIAL_FIELDS = ("username", "email")


@admin.register(User, site=government_admin)
class AccountAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "first_name",
        "last_name",
        "linked_citizen",
        "is_active",
        "is_staff",
        "is_superuser",
    )
    list_filter = ("is_active", "is_staff", "is_superuser", "groups")
    search_fields = ("username", "first_name", "last_name", "email")
    list_select_related = ("citizen",)

    @admin.display(description="Citizen")
    def linked_citizen(self, obj):
        citizen = getattr(obj, "citizen", None)
        return citizen.citizen_id if citizen else "—"

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        readonly += ["last_login", "date_joined"]
        if not request.user.is_superuser:
            # Only superusers may grant or change privileges.
            readonly += PRIVILEGE_FIELDS
            # Otherwise an officer could take over a citizen's account.
            readonly += CREDENTIAL_FIELDS
        return readonly

    def _is_privileged(self, obj):
        return obj is not None and (obj.is_staff or obj.is_superuser)

    def has_add_permission(self, request):
        # Citizen accounts are only created through identity-verified sign-up.
        # Staff accounts are created by superusers.
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        if self._is_privileged(obj) and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def user_change_password(self, request, id, form_url=""):
        # Setting someone's password is taking over their account: superusers only.
        if not request.user.is_superuser:
            raise PermissionDenied
        return super().user_change_password(request, id, form_url)

    def get_search_results(self, request, queryset, search_term):
        queryset, may_have_duplicates = super().get_search_results(
            request, queryset, search_term
        )
        # The citizen form's account picker only offers accounts the officer is
        # allowed to link (the form re-checks this on submit).
        if (
            request.GET.get("model_name") == "citizen"
            and request.GET.get("field_name") == "user"
            and not request.user.is_superuser
        ):
            from citizenship.admin import linkable_accounts

            queryset = queryset & linkable_accounts()
        return queryset, may_have_duplicates

    def has_delete_permission(self, request, obj=None):
        if self._is_privileged(obj) and not request.user.is_superuser:
            return False
        return super().has_delete_permission(request, obj)
