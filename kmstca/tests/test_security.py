import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse

User = get_user_model()
PASSWORD = "a-Sufficiently-l0ng-passphrase"


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser("root", password=PASSWORD)


def login_urls(settings):
    return {
        "cms": f"/{settings.CMS_ADMIN_PATH}/login/",
        "gov": f"/{settings.GOV_ADMIN_PATH}/login/",
        "wagtail-frontend": reverse("wagtailcore_login"),
    }


@pytest.mark.parametrize("portal", ["cms", "gov", "wagtail-frontend"])
def test_every_login_page_limits_password_guessing(client, superuser, settings, portal):
    url = login_urls(settings)[portal]
    for _ in range(8):
        client.post(url, {"username": "root", "password": "wrong"})
    # Even the right password is refused while the account is locked.
    client.post(url, {"username": "root", "password": PASSWORD})
    assert "_auth_user_id" not in client.session


def test_lock_is_shared_across_login_pages(client, superuser, settings):
    urls = login_urls(settings)
    for _ in range(8):
        client.post(urls["wagtail-frontend"], {"username": "root", "password": "x"})
    client.post(urls["gov"], {"username": "root", "password": PASSWORD})
    assert "_auth_user_id" not in client.session


def test_successful_login_resets_account_failures(client, superuser, settings):
    url = login_urls(settings)["gov"]
    for _ in range(7):
        client.post(url, {"username": "root", "password": "wrong"})
    client.post(url, {"username": "root", "password": PASSWORD})
    assert "_auth_user_id" in client.session
    client.logout()
    for _ in range(7):
        client.post(url, {"username": "root", "password": "wrong"})
    client.post(url, {"username": "root", "password": PASSWORD})
    assert "_auth_user_id" in client.session


def test_username_case_does_not_bypass_lock(client, superuser, settings):
    url = login_urls(settings)["gov"]
    for i in range(8):
        client.post(url, {"username": "ROOT" if i % 2 else "root", "password": "x"})
    client.post(url, {"username": "root", "password": PASSWORD})
    assert "_auth_user_id" not in client.session


def test_csp_sent_in_report_only_mode(client, db):
    response = client.get(reverse("citizenship:login"))
    assert "Content-Security-Policy-Report-Only" in response
    assert "Content-Security-Policy" not in response
    assert "object-src 'none'" in response["Content-Security-Policy-Report-Only"]


def test_wagtail_user_editor_is_superuser_only(client, db, settings):
    from django.contrib.auth.models import Permission

    editor = User.objects.create_user("editor", password=PASSWORD, is_staff=True)
    editor.user_permissions.add(
        *Permission.objects.filter(
            codename__in=["access_admin", "change_user", "view_user"]
        )
    )
    victim = User.objects.create_user("victim", password=PASSWORD)
    client.force_login(editor)
    assert client.get(f"/{settings.CMS_ADMIN_PATH}/").status_code == 200
    edit = reverse("wagtailusers_users:edit", args=[victim.pk])
    assert client.get(edit).status_code == 404

    client.force_login(User.objects.create_superuser("root", password=PASSWORD))
    assert client.get(edit).status_code == 200
