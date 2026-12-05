"""Citizen records in the government admin portal (see govadmin)."""

from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.template.response import TemplateResponse
from django.utils import timezone

from citizenship.models import Citizen, RegistrationCode
from govadmin.sites import government_admin


def linkable_accounts():
    """Accounts a non-superuser officer may link to a citizen."""
    return get_user_model().objects.filter(
        is_staff=False, is_superuser=False, citizen__isnull=True
    )


class RegistrationCodeInline(admin.TabularInline):
    model = RegistrationCode
    extra = 0
    can_delete = False
    fields = ("state", "created_at", "expires_at", "used_at", "revoked_at")
    fields += ("failed_attempts", "issued_by")
    readonly_fields = fields
    verbose_name_plural = "Registration codes (plaintext is never stored)"

    @admin.display(description="State")
    def state(self, obj):
        return obj.state

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Citizen, site=government_admin)
class CitizenAdmin(admin.ModelAdmin):
    list_display = (
        "citizen_id",
        "family_name",
        "given_names",
        "date_of_birth",
        "status",
        "has_account",
    )
    list_filter = ("status", ("user", admin.EmptyFieldListFilter))
    search_fields = ("=citizen_id", "family_name", "given_names")
    autocomplete_fields = ("user",)
    inlines = (RegistrationCodeInline,)
    actions = ("issue_registration_codes", "revoke_registration_codes")
    fieldsets = (
        (None, {"fields": ("citizen_id", "status")}),
        (
            "Identity",
            {
                "fields": (
                    "given_names",
                    "family_name",
                    "date_of_birth",
                    "place_of_birth",
                    "postal_address",
                )
            },
        ),
        ("Mēn Samitis account", {"fields": ("user",)}),
        ("Internal", {"fields": ("notes", "created_at", "updated_at")}),
    )

    @admin.display(boolean=True, description="Account")
    def has_account(self, obj):
        return obj.user_id is not None

    def get_readonly_fields(self, request, obj=None):
        readonly = ["created_at", "updated_at"]
        if obj is not None:
            # Citizen IDs are permanent once allocated.
            readonly.append("citizen_id")
            if obj.user_id is not None and not request.user.is_superuser:
                # Re-pointing a citizen at another account would let an officer
                # act as that citizen. Only superusers may change or remove a link.
                readonly.append("user")
        return readonly

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user" and not request.user.is_superuser:
            # Officers may only link ordinary accounts not linked elsewhere,
            # never staff or superuser accounts (including their own). Enforced
            # on submit, since form validation uses this queryset.
            kwargs["queryset"] = linkable_accounts()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.user_id is not None or not obj.is_active:
            # A linked or inactive citizen must not hold a redeemable code.
            RegistrationCode.objects.filter(citizen=obj).outstanding().update(
                revoked_at=timezone.now()
            )

    def _can_manage_codes(self, request):
        return request.user.has_perm("citizenship.add_registrationcode")

    def has_issue_registration_codes_permission(self, request):
        return self._can_manage_codes(request)

    def has_revoke_registration_codes_permission(self, request):
        return self._can_manage_codes(request)

    @admin.action(
        description="Issue registration letters for selected citizens",
        permissions=["issue_registration_codes"],
    )
    def issue_registration_codes(self, request, queryset):
        letters, skipped = [], []
        for citizen in queryset:
            if not citizen.is_active or citizen.user_id is not None:
                skipped.append(citizen)
                continue
            _, plaintext = RegistrationCode.issue(citizen, issued_by=request.user)
            self.log_change(request, citizen, "Issued a new registration code.")
            letters.append({"citizen": citizen, "code": plaintext})
        if skipped:
            self.message_user(
                request,
                f"Skipped {len(skipped)} citizen(s) who are inactive or already "
                "have an account.",
                messages.WARNING,
            )
        if not letters:
            return None
        response = TemplateResponse(
            request,
            "citizenship/admin/registration_letters.html",
            {
                **self.admin_site.each_context(request),
                "title": "Registration letters",
                "letters": letters,
                "opts": self.model._meta,
            },
        )
        # The plaintext codes appear only in this response; keep it out of caches.
        response["Cache-Control"] = "no-store"
        return response

    @admin.action(
        description="Revoke outstanding registration codes",
        permissions=["revoke_registration_codes"],
    )
    def revoke_registration_codes(self, request, queryset):
        count = (
            RegistrationCode.objects.filter(citizen__in=queryset)
            .outstanding()
            .update(revoked_at=timezone.now())
        )
        for citizen in queryset:
            self.log_change(request, citizen, "Revoked outstanding registration codes.")
        self.message_user(request, f"Revoked {count} registration code(s).")
