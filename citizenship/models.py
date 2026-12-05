import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.db.models import Q
from django.utils import timezone

from citizenship import citizen_id as cid

# Unambiguous upper-case alphabet (no 0/O, 1/I/L, U). 16 characters from a
# 30-symbol alphabet gives ~78 bits of entropy.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"
CODE_LENGTH = 16
CODE_GROUP = 4


def normalise_code(raw: str) -> str:
    return "".join(ch for ch in (raw or "").upper() if ch.isalnum())


def format_code(code: str) -> str:
    return "-".join(code[i : i + CODE_GROUP] for i in range(0, len(code), CODE_GROUP))


class CitizenStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    DECEASED = "deceased", "Deceased"
    RENOUNCED = "renounced", "Renounced"
    REVOKED = "revoked", "Revoked"


class Citizen(models.Model):
    citizen_id = models.CharField(
        "citizen ID",
        max_length=cid.LENGTH,
        unique=True,
        blank=True,
        validators=[cid.validate_citizen_id],
        help_text="Leave empty to allocate a new ID from the date of birth.",
    )
    given_names = models.CharField(max_length=150)
    family_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    place_of_birth = models.CharField(max_length=150, blank=True)
    postal_address = models.TextField(
        blank=True, help_text="Where registration letters are posted."
    )
    status = models.CharField(
        max_length=16, choices=CitizenStatus.choices, default=CitizenStatus.ACTIVE
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="citizen",
        help_text="The Mēn Samitis account belonging to this citizen, if any.",
    )
    notes = models.TextField(
        blank=True, help_text="Internal notes. Never shown publicly."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["family_name", "given_names"]
        constraints = [
            models.CheckConstraint(
                condition=Q(citizen_id__regex=r"^\d{11}$"),
                name="citizen_id_eleven_digits",
            )
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.citizen_id})"

    @property
    def full_name(self) -> str:
        return f"{self.given_names} {self.family_name}"

    @property
    def is_active(self) -> bool:
        return self.status == CitizenStatus.ACTIVE

    def clean(self):
        super().clean()
        if not self.date_of_birth:
            return
        try:
            cid.encode_date(self.date_of_birth)
        except ValueError as e:
            raise ValidationError({"date_of_birth": str(e)}) from e
        if not self.citizen_id:
            self._allocate_citizen_id()
        elif cid.is_valid(self.citizen_id):
            if cid.decode_date(self.citizen_id) != self.date_of_birth:
                raise ValidationError(
                    {"citizen_id": "Citizen ID does not match the date of birth."}
                )

    def _allocate_citizen_id(self):
        self.citizen_id = cid.generate(
            self.date_of_birth, lambda c: Citizen.objects.filter(citizen_id=c).exists()
        )
        self._citizen_id_allocated = True

    def save(self, *args, **kwargs):
        if not self.citizen_id:
            self._allocate_citizen_id()
        if not getattr(self, "_citizen_id_allocated", False):
            return super().save(*args, **kwargs)
        # The ID was allocated here, so if a concurrent save took the same serial
        # we can safely pick another.
        for _ in range(5):
            try:
                with transaction.atomic():
                    super().save(*args, **kwargs)
                self._citizen_id_allocated = False
                return
            except IntegrityError:
                if not Citizen.objects.filter(citizen_id=self.citizen_id).exists():
                    raise
                self._allocate_citizen_id()
        raise RuntimeError("Could not allocate a citizen ID")


class RegistrationCodeQuerySet(models.QuerySet):
    def outstanding(self):
        return self.filter(used_at__isnull=True, revoked_at__isnull=True)


class RegistrationCode(models.Model):
    """A one-time secret posted to a citizen, proving their identity at sign-up.

    Only a hash is stored. The plaintext exists only at issue time.
    """

    MAX_FAILED_ATTEMPTS = 20

    citizen = models.ForeignKey(
        Citizen, on_delete=models.CASCADE, related_name="registration_codes"
    )
    code_hash = models.CharField(max_length=256, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    failed_attempts = models.PositiveIntegerField(default=0)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    objects = RegistrationCodeQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["citizen"],
                condition=Q(used_at__isnull=True, revoked_at__isnull=True),
                name="one_outstanding_registration_code_per_citizen",
            )
        ]

    def __str__(self) -> str:
        return f"Registration code for {self.citizen.citizen_id} ({self.state})"

    @property
    def state(self) -> str:
        if self.used_at:
            return "used"
        if self.revoked_at:
            return "revoked"
        if self.expires_at <= timezone.now():
            return "expired"
        if self.failed_attempts >= self.MAX_FAILED_ATTEMPTS:
            return "locked"
        return "outstanding"

    @property
    def is_usable(self) -> bool:
        return self.state == "outstanding"

    def matches(self, raw: str) -> bool:
        return check_password(normalise_code(raw), self.code_hash, setter=None)

    @classmethod
    @transaction.atomic
    def issue(cls, citizen: Citizen, issued_by=None) -> tuple["RegistrationCode", str]:
        """Revoke any outstanding code and issue a new one.

        Returns the saved code and its formatted plaintext, which must be shown
        once and never stored.
        """
        Citizen.objects.select_for_update().get(pk=citizen.pk)
        now = timezone.now()
        cls.objects.filter(citizen=citizen).outstanding().update(revoked_at=now)
        raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        code = cls.objects.create(
            citizen=citizen,
            code_hash=make_password(raw),
            expires_at=now
            + timedelta(days=settings.CITIZENSHIP_REGISTRATION_CODE_VALID_DAYS),
            issued_by=issued_by,
        )
        return code, format_code(raw)
