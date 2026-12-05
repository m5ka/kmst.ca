import logging

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from citizenship import citizen_id as cid
from citizenship.models import Citizen, CitizenStatus, RegistrationCode

logger = logging.getLogger(__name__)


class IdentityNotVerified(Exception):
    """Generic failure. Deliberately does not say which part was wrong."""


class AccountAlreadyExists(Exception):
    pass


def _burn_time(secret: str) -> None:
    # Spend the same time hashing as a real check, so response timing does not
    # reveal whether a citizen ID exists or has an outstanding code.
    make_password(secret)


def verify_identity(citizen_id: str, raw_code: str) -> RegistrationCode:
    """Check a citizen ID and registration code pair.

    Returns the matching code on success. Raises ``IdentityNotVerified`` on any
    failure, and ``AccountAlreadyExists`` only once the code has been proven.
    """
    citizen_id = cid.normalise(citizen_id)
    code = None
    if cid.is_valid(citizen_id):
        code = (
            RegistrationCode.objects.outstanding()
            .select_related("citizen")
            .filter(
                citizen__citizen_id=citizen_id, citizen__status=CitizenStatus.ACTIVE
            )
            .first()
        )
    if code is None:
        _burn_time(raw_code)
        raise IdentityNotVerified

    # Always hash, so an unusable code is indistinguishable by timing.
    matched = code.matches(raw_code)
    if not (matched and code.is_usable):
        RegistrationCode.objects.filter(pk=code.pk).update(
            failed_attempts=F("failed_attempts") + 1
        )
        logger.warning("Failed registration attempt for citizen %s", code.citizen.pk)
        raise IdentityNotVerified

    if code.citizen.user_id is not None:
        raise AccountAlreadyExists
    return code


def create_account(code: RegistrationCode, password: str, email: str = ""):
    """Create a citizen account using a verified registration code.

    Re-checks everything under row locks so a code can only ever be redeemed once
    and a citizen can only ever have one account.
    """
    User = get_user_model()
    with transaction.atomic():
        citizen = Citizen.objects.select_for_update().get(pk=code.citizen_id)
        code = RegistrationCode.objects.select_for_update().get(pk=code.pk)
        if not code.is_usable or not citizen.is_active:
            raise IdentityNotVerified
        if citizen.user_id is not None:
            raise AccountAlreadyExists
        if User.objects.filter(username=citizen.citizen_id).exists():
            raise AccountAlreadyExists

        # Explicitly unprivileged. Nothing from the request can set these.
        user = User(
            username=citizen.citizen_id,
            email=email,
            first_name=citizen.given_names[:150],
            last_name=citizen.family_name[:150],
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
        user.set_password(password)
        user.save()

        citizen.user = user
        citizen.save(update_fields=["user", "updated_at"])
        code.used_at = timezone.now()
        code.save(update_fields=["used_at"])

    logger.info("Citizen %s registered a Mēn Samitis account", citizen.pk)
    return user


def authenticate_citizen(request, citizen_id: str, password: str):
    """Authenticate by citizen ID and password.

    Only accounts linked to an active citizen can sign in to Mēn Samitis.
    """
    citizen_id = cid.normalise(citizen_id)
    citizen = None
    if cid.is_valid(citizen_id):
        citizen = (
            Citizen.objects.select_related("user")
            .filter(citizen_id=citizen_id, user__isnull=False)
            .first()
        )
    if citizen is None:
        _burn_time(password)
        return None
    user = authenticate(
        request, username=citizen.user.get_username(), password=password
    )
    if user is None or user.pk != citizen.user_id or not citizen.is_active:
        return None
    return user
