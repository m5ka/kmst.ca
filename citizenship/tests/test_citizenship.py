from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from citizenship import citizen_id as cid
from citizenship.forms import TOO_MANY_ATTEMPTS_ERROR
from citizenship.models import Citizen, CitizenStatus, RegistrationCode

User = get_user_model()
PASSWORD = "a-Sufficiently-l0ng-passphrase"


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def citizen(db):
    return Citizen.objects.create(
        given_names="Anna", family_name="Kasnī", date_of_birth=date(1990, 5, 17)
    )


@pytest.fixture
def issued(citizen):
    code, plaintext = RegistrationCode.issue(citizen)
    return citizen, code, plaintext


def register(client, citizen_id, code, password=PASSWORD, **extra):
    return client.post(
        reverse("citizenship:register"),
        {
            "citizen_id": citizen_id,
            "code": code,
            "password1": password,
            "password2": password,
            **extra,
        },
    )


# Models


def test_citizen_id_allocated_from_date_of_birth(citizen):
    assert cid.is_valid(citizen.citizen_id)
    assert cid.decode_date(citizen.citizen_id) == citizen.date_of_birth


def test_citizen_id_must_match_date_of_birth(db):
    other = cid.build(date(1991, 1, 1), 1)
    c = Citizen(
        citizen_id=other,
        given_names="A",
        family_name="B",
        date_of_birth=date(1990, 5, 17),
    )
    with pytest.raises(ValidationError):
        c.full_clean()


def test_code_stored_only_as_hash(issued):
    _, code, plaintext = issued
    assert plaintext.replace("-", "") not in code.code_hash
    assert code.matches(plaintext)
    assert code.matches(plaintext.lower().replace("-", " "))
    assert not code.matches("AAAA-AAAA-AAAA-AAAA")


def test_issuing_revokes_previous_code(issued):
    citizen, old, _ = issued
    new, _ = RegistrationCode.issue(citizen)
    old.refresh_from_db()
    assert old.revoked_at is not None
    assert list(RegistrationCode.objects.outstanding()) == [new]


# Registration


def test_register_success(client, issued):
    citizen, code, plaintext = issued
    response = register(client, citizen.citizen_id, plaintext, email="a@example.com")
    assert response.status_code == 302
    citizen.refresh_from_db()
    user = citizen.user
    assert user.username == citizen.citizen_id
    assert user.check_password(PASSWORD)
    assert not user.is_staff and not user.is_superuser
    assert not user.groups.exists() and not user.user_permissions.exists()
    code.refresh_from_db()
    assert code.used_at is not None
    assert client.get(reverse("citizenship:dashboard")).status_code == 200


def test_register_ignores_privilege_fields(client, issued):
    citizen, _, plaintext = issued
    register(
        client,
        citizen.citizen_id,
        plaintext,
        is_staff="on",
        is_superuser="on",
        username="admin",
    )
    citizen.refresh_from_db()
    assert citizen.user.username == citizen.citizen_id
    assert not citizen.user.is_staff and not citizen.user.is_superuser


def test_code_cannot_be_reused(client, issued):
    citizen, _, plaintext = issued
    register(client, citizen.citizen_id, plaintext)
    client.logout()
    response = register(client, citizen.citizen_id, plaintext)
    assert response.status_code == 200
    assert User.objects.count() == 1


def test_wrong_code_rejected_and_counted(client, issued):
    citizen, code, _ = issued
    response = register(client, citizen.citizen_id, "AAAA-AAAA-AAAA-AAAA")
    assert response.status_code == 200
    assert not User.objects.exists()
    code.refresh_from_db()
    assert code.failed_attempts == 1


def test_error_does_not_reveal_whether_citizen_exists(client, issued):
    citizen, _, _ = issued
    unknown = cid.build(date(1980, 1, 1), 1)
    a = register(client, citizen.citizen_id, "AAAA-AAAA-AAAA-AAAA")
    b = register(client, unknown, "AAAA-AAAA-AAAA-AAAA")
    assert a.context["form"].non_field_errors() == b.context["form"].non_field_errors()


def test_code_for_other_citizen_rejected(client, issued):
    _, _, plaintext = issued
    other = Citizen.objects.create(
        given_names="B", family_name="C", date_of_birth=date(1985, 3, 3)
    )
    response = register(client, other.citizen_id, plaintext)
    assert response.status_code == 200
    assert not User.objects.exists()


@pytest.mark.parametrize("state", ["expired", "revoked", "locked"])
def test_unusable_code_rejected(client, issued, state):
    citizen, code, plaintext = issued
    if state == "expired":
        code.expires_at = timezone.now() - timedelta(seconds=1)
    elif state == "revoked":
        code.revoked_at = timezone.now()
    else:
        code.failed_attempts = RegistrationCode.MAX_FAILED_ATTEMPTS
    code.save()
    assert register(client, citizen.citizen_id, plaintext).status_code == 200
    assert not User.objects.exists()


def test_inactive_citizen_cannot_register(client, issued):
    citizen, _, plaintext = issued
    citizen.status = CitizenStatus.DECEASED
    citizen.save()
    assert register(client, citizen.citizen_id, plaintext).status_code == 200
    assert not User.objects.exists()


def test_citizen_with_account_cannot_register_again(client, issued):
    citizen, _, plaintext = issued
    citizen.user = User.objects.create_user("existing", password=PASSWORD)
    citizen.save()
    assert register(client, citizen.citizen_id, plaintext).status_code == 200
    assert User.objects.count() == 1


def test_registration_throttled_per_citizen(client, issued):
    citizen, _, plaintext = issued
    for _ in range(5):
        register(client, citizen.citizen_id, "AAAA-AAAA-AAAA-AAAA")
    # Even the right code is refused while throttled.
    response = register(client, citizen.citizen_id, plaintext)
    assert TOO_MANY_ATTEMPTS_ERROR in response.context["form"].non_field_errors()
    assert not User.objects.exists()


# Login


@pytest.fixture
def citizen_user(client, issued):
    citizen, _, plaintext = issued
    register(client, citizen.citizen_id, plaintext)
    client.logout()
    citizen.refresh_from_db()
    return citizen


def login(client, citizen_id, password=PASSWORD):
    return client.post(
        reverse("citizenship:login"), {"citizen_id": citizen_id, "password": password}
    )


def test_login_with_citizen_id(client, citizen_user):
    response = login(client, citizen_user.citizen_id)
    assert response.status_code == 302
    assert client.get(reverse("citizenship:dashboard")).status_code == 200


def test_login_wrong_password(client, citizen_user):
    assert login(client, citizen_user.citizen_id, "wrong").status_code == 200
    assert client.get(reverse("citizenship:dashboard")).status_code == 302


def test_login_refused_for_inactive_citizen(client, citizen_user):
    citizen_user.status = CitizenStatus.REVOKED
    citizen_user.save()
    assert login(client, citizen_user.citizen_id).status_code == 200


def test_login_throttled(client, citizen_user):
    for _ in range(8):
        login(client, citizen_user.citizen_id, "wrong")
    assert login(client, citizen_user.citizen_id).status_code == 200


def test_login_open_redirect_blocked(client, citizen_user):
    response = client.post(
        reverse("citizenship:login"),
        {
            "citizen_id": citizen_user.citizen_id,
            "password": PASSWORD,
            "next": "https://evil.example/",
        },
    )
    assert response.url == reverse("citizenship:dashboard")


def test_staff_without_citizen_sees_explanation(client, db):
    staff = User.objects.create_user("staff", password=PASSWORD, is_staff=True)
    client.force_login(staff)
    response = client.get(reverse("citizenship:dashboard"))
    assert response.status_code == 403
    assert "citizenship/no_citizen.html" in [t.name for t in response.templates]
    assert response.context["cms_admin_url"] is None
    assert response.context["gov_admin_url"] is None


def test_no_citizen_screen_links_only_permitted_portals(client, db):
    editor = User.objects.create_user("editor", password=PASSWORD, is_staff=True)
    editor.user_permissions.add(
        Permission.objects.get(
            codename="access_admin", content_type__app_label="wagtailadmin"
        )
    )
    client.force_login(editor)
    response = client.get(reverse("citizenship:dashboard"))
    assert response.context["cms_admin_url"] == reverse("wagtailadmin_home")
    assert response.context["gov_admin_url"] is None


def test_superuser_without_citizen_sees_both_portals(client, db):
    root = User.objects.create_superuser("root", password=PASSWORD)
    client.force_login(root)
    response = client.get(reverse("citizenship:dashboard"))
    assert response.status_code == 403
    assert response.context["cms_admin_url"] and response.context["gov_admin_url"]


def test_non_citizen_register_redirects_to_explanation(client, db):
    staff = User.objects.create_user("staff", password=PASSWORD, is_staff=True)
    client.force_login(staff)
    response = client.get(reverse("citizenship:register"), follow=True)
    assert "citizenship/no_citizen.html" in [t.name for t in response.templates]


def test_inactive_citizen_session_sees_explanation(client, citizen_user):
    client.force_login(citizen_user.user)
    citizen_user.status = CitizenStatus.RENOUNCED
    citizen_user.save()
    response = client.get(reverse("citizenship:dashboard"))
    assert response.status_code == 403
    assert "citizenship/citizen_inactive.html" in [t.name for t in response.templates]
    assert "renounced" in response.content.decode()


# Error pages


def test_csrf_failure_uses_site_layout(db):
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    response = client.post(reverse("citizenship:login"), {})
    assert response.status_code == 403
    assert "403_csrf.html" in [t.name for t in response.templates]
    assert "error_base.html" in [t.name for t in response.templates]


def test_generic_403_uses_site_layout(rf, db):
    from django.contrib.auth.models import AnonymousUser
    from django.core.exceptions import PermissionDenied
    from django.views.defaults import permission_denied

    request = rf.get("/somewhere/")
    request.user = AnonymousUser()
    response = permission_denied(request, PermissionDenied())
    assert response.status_code == 403
    assert 'class="lost__code"' in response.content.decode()  # error_base hero


# Admin separation


def cms_url(settings):
    return f"/{settings.CMS_ADMIN_PATH}/"


def gov_url(settings):
    return f"/{settings.GOV_ADMIN_PATH}/"


def test_old_admin_paths_gone(client, db):
    assert client.get("/admin/").status_code == 404
    assert client.get("/django-admin/").status_code == 404


def test_citizen_gets_404_on_both_admins(client, citizen_user, settings):
    client.force_login(citizen_user.user)
    for url in (cms_url(settings), gov_url(settings)):
        assert client.get(url).status_code == 404
        assert client.get(url + "login/").status_code == 404


def test_anonymous_sees_admin_logins(client, db, settings):
    assert client.get(cms_url(settings)).status_code == 302
    assert client.get(gov_url(settings)).status_code == 302
    assert client.get(gov_url(settings) + "login/").status_code == 200


def test_cms_editor_cannot_enter_government_admin(client, db, settings):
    editor = User.objects.create_user("editor", password=PASSWORD, is_staff=True)
    editor.user_permissions.add(
        Permission.objects.get(
            codename="access_admin", content_type__app_label="wagtailadmin"
        )
    )
    client.force_login(editor)
    assert client.get(cms_url(settings)).status_code == 200
    assert client.get(gov_url(settings)).status_code == 404


@pytest.fixture
def gov_officer(db):
    officer = User.objects.create_user("officer", password=PASSWORD, is_staff=True)
    group = Group.objects.create(name="Registry officers")
    group.permissions.add(
        *Permission.objects.filter(
            content_type__app_label="citizenship",
            codename__in=[
                "view_citizen",
                "add_citizen",
                "change_citizen",
                "add_registrationcode",
            ],
        ),
        *Permission.objects.filter(
            content_type__app_label="kmstca", codename__in=["view_user", "change_user"]
        ),
        Permission.objects.get(
            content_type__app_label="govadmin", codename="access_government_admin"
        ),
    )
    officer.groups.add(group)
    return officer


def test_gov_officer_cannot_enter_cms(client, gov_officer, settings):
    client.force_login(gov_officer)
    assert client.get(gov_url(settings)).status_code == 200
    assert client.get(cms_url(settings)).status_code == 404


def test_gov_admin_requires_staff_flag(client, gov_officer, settings):
    gov_officer.is_staff = False
    gov_officer.save()
    client.force_login(gov_officer)
    assert client.get(gov_url(settings)).status_code == 404


def test_gov_officer_can_issue_letters(client, gov_officer, citizen, settings):
    client.force_login(gov_officer)
    response = client.post(
        f"{gov_url(settings)}citizenship/citizen/",
        {"action": "issue_registration_codes", "_selected_action": [citizen.pk]},
    )
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    code = RegistrationCode.objects.get(citizen=citizen)
    assert code.issued_by == gov_officer
    plaintext = response.context["letters"][0]["code"]
    assert code.matches(plaintext)


def test_gov_officer_cannot_escalate_privileges(
    client, gov_officer, citizen_user, settings
):
    client.force_login(gov_officer)
    target = citizen_user.user
    url = f"{gov_url(settings)}kmstca/user/{target.pk}/change/"
    response = client.post(
        url,
        {
            "username": target.username,
            "first_name": "Changed",
            "is_active": "on",
            "is_staff": "on",
            "is_superuser": "on",
            "date_joined_0": "2026-01-01",
            "date_joined_1": "00:00:00",
        },
    )
    assert response.status_code == 302  # saved, not a validation error
    target.refresh_from_db()
    assert target.first_name == "Changed"
    assert not target.is_staff and not target.is_superuser


def test_gov_officer_cannot_edit_staff_accounts(client, gov_officer, settings):
    client.force_login(gov_officer)
    admin = User.objects.create_superuser("root", password=PASSWORD)
    url = f"{gov_url(settings)}kmstca/user/{admin.pk}/password/"
    assert client.get(url).status_code == 403


def test_password_help_follows_active_language(db, monkeypatch):
    from django.contrib.auth.password_validation import MinimumLengthValidator
    from django.utils import translation

    from citizenship.forms import CitizenPasswordChangeForm, RegistrationForm

    monkeypatch.setattr(
        MinimumLengthValidator, "get_help_text", lambda self: translation.get_language()
    )
    user = User.objects.create_user("someone", password=PASSWORD)
    for lang in ("en", "x-wadgaris"):
        with translation.override(lang):
            assert lang in RegistrationForm().fields["password1"].help_text
            assert (
                lang
                in CitizenPasswordChangeForm(user).fields["new_password1"].help_text
            )


def test_too_many_attempts_does_not_reveal_which_ids_exist(client, citizen_user):
    unknown = cid.build(date(1980, 1, 1), 1)
    for target in (citizen_user.citizen_id, unknown):
        for _ in range(8):
            login(client, target, "wrong")
        response = login(client, target, "wrong")
        assert TOO_MANY_ATTEMPTS_ERROR in response.context["form"].non_field_errors()


def test_officer_cannot_relink_a_citizen(client, gov_officer, citizen_user, settings):
    other = User.objects.create_user("spare", password=PASSWORD)
    client.force_login(gov_officer)
    url = f"{gov_url(settings)}citizenship/citizen/{citizen_user.pk}/change/"
    client.post(
        url,
        {
            "status": "active",
            "given_names": citizen_user.given_names,
            "family_name": citizen_user.family_name,
            "date_of_birth": citizen_user.date_of_birth.isoformat(),
            "user": other.pk,
            "registration_codes-TOTAL_FORMS": "0",
            "registration_codes-INITIAL_FORMS": "0",
        },
    )
    citizen_user.refresh_from_db()
    assert citizen_user.user.username == citizen_user.citizen_id


def test_officer_cannot_link_staff_account(client, gov_officer, citizen, settings):
    client.force_login(gov_officer)
    url = f"{gov_url(settings)}citizenship/citizen/{citizen.pk}/change/"
    response = client.post(
        url,
        {
            "status": "active",
            "given_names": citizen.given_names,
            "family_name": citizen.family_name,
            "date_of_birth": citizen.date_of_birth.isoformat(),
            "user": gov_officer.pk,
            "registration_codes-TOTAL_FORMS": "0",
            "registration_codes-INITIAL_FORMS": "0",
        },
    )
    assert response.status_code == 200  # form error, not saved
    citizen.refresh_from_db()
    assert citizen.user is None


def test_officer_can_link_ordinary_unlinked_account(
    client, gov_officer, citizen, settings
):
    spare = User.objects.create_user("spare", password=PASSWORD)
    client.force_login(gov_officer)
    url = f"{gov_url(settings)}citizenship/citizen/{citizen.pk}/change/"
    response = client.post(
        url,
        {
            "status": "active",
            "given_names": citizen.given_names,
            "family_name": citizen.family_name,
            "date_of_birth": citizen.date_of_birth.isoformat(),
            "user": spare.pk,
            "registration_codes-TOTAL_FORMS": "0",
            "registration_codes-INITIAL_FORMS": "0",
        },
    )
    assert response.status_code == 302
    citizen.refresh_from_db()
    assert citizen.user == spare


def test_officer_cannot_set_citizen_password(
    client, gov_officer, citizen_user, settings
):
    target = citizen_user.user
    client.force_login(gov_officer)
    url = f"{gov_url(settings)}kmstca/user/{target.pk}/password/"
    assert client.get(url).status_code == 403
    response = client.post(
        url, {"password1": "Hijacked-passw0rd!", "password2": "Hijacked-passw0rd!"}
    )
    assert response.status_code == 403
    target.refresh_from_db()
    assert target.check_password(PASSWORD)


def test_officer_cannot_change_account_email_or_username(
    client, gov_officer, citizen_user, settings
):
    target = citizen_user.user
    client.force_login(gov_officer)
    response = client.post(
        f"{gov_url(settings)}kmstca/user/{target.pk}/change/",
        {
            "username": "hijacked",
            "email": "attacker@example.com",
            "first_name": "Still",
            "is_active": "on",
        },
    )
    assert response.status_code == 302
    target.refresh_from_db()
    assert target.first_name == "Still"  # ordinary edits still work
    assert target.username == citizen_user.citizen_id
    assert target.email != "attacker@example.com"
