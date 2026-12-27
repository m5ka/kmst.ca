import hashlib
from concurrent.futures import ThreadPoolExecutor

import polib
import pytest
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import MinimumLengthValidator
from django.template import engines
from django.urls import reverse
from django.utils import translation

from translations.apps import reload_catalogues
from translations.merge import merge_all

REQUIRED = "This field is required."
MIN_LENGTH = "Your password must contain at least %(min_length)d character."


@pytest.fixture
def live_po(settings, tmp_path):
    merge_all(settings.REPO_LOCALE_DIR, tmp_path)
    settings.LOCALE_PATHS = [tmp_path, settings.REPO_LOCALE_DIR]
    reload_catalogues()
    yield tmp_path / "x_Wadgaris" / "LC_MESSAGES" / "django.po"
    settings.LOCALE_PATHS = [settings.REPO_LOCALE_DIR]
    reload_catalogues()


@pytest.fixture
def base_url(settings):
    return f"/{settings.CMS_ADMIN_PATH}/translations/"


def sign_in(client, *permissions, **fields):
    user = get_user_model().objects.create_user("u", "u@example.com", "x", **fields)
    group = Group.objects.create(name="g")
    group.permissions.set(Permission.objects.filter(codename__in=permissions))
    user.groups.add(group)
    client.force_login(user)


@pytest.fixture
def translator(client, db):
    sign_in(client, "access_admin", "edit_translations")
    return client


def save(client, base_url, live_po, msgid, *texts):
    entry = polib.pofile(str(live_po)).find(msgid)
    name = "m_" + hashlib.md5((entry.msgid + entry.msgstr).encode()).hexdigest()
    names = [f"{name}_{i}" for i in range(len(texts))] if len(texts) > 1 else [name]
    url = f"{base_url}files/project/x-wadgaris/0/"
    return client.post(url, dict(zip(names, texts)), follow=True)


def shown():
    return str(forms.CharField().error_messages["required"])


def test_edit_shows_immediately_in_every_thread(translator, base_url, live_po):
    with ThreadPoolExecutor(1) as other_thread:

        def visit_admin_then_site():
            with translation.override("en"):
                pass  # leaves the catalogue loaded in this thread
            return shown()

        assert other_thread.submit(visit_admin_then_site).result() == shown()
        response = save(translator, base_url, live_po, REQUIRED, "Neujā")
        assert response.status_code == 200
        assert shown() == "Neujā"
        assert other_thread.submit(shown).result() == "Neujā"
    with translation.override("en"):
        assert shown() == REQUIRED


def test_clearing_returns_to_the_default(translator, base_url, live_po):
    default = shown()
    save(translator, base_url, live_po, REQUIRED, "Neujā")
    save(translator, base_url, live_po, REQUIRED, "")
    assert shown() == default


def test_broken_placeholder_is_refused(translator, base_url, live_po):
    before = MinimumLengthValidator().get_help_text()
    response = save(
        translator, base_url, live_po, MIN_LENGTH, "%(nope)d a", "%(nope)d b"
    )
    assert "Not saved" in response.content.decode()
    assert "nope" not in live_po.read_text(encoding="utf-8")
    assert MinimumLengthValidator().get_help_text() == before


def test_valid_plural_is_saved(translator, base_url, live_po):
    save(
        translator,
        base_url,
        live_po,
        MIN_LENGTH,
        "a %(min_length)d",
        "b %(min_length)d",
    )
    assert MinimumLengthValidator(8).get_help_text() == "b 8"


def test_editor_identity_is_not_stored(translator, base_url, live_po):
    save(translator, base_url, live_po, REQUIRED, "Neujā")
    assert "u@example.com" not in live_po.read_text(encoding="utf-8")


def test_only_the_live_file_is_offered(translator, base_url, live_po, settings):
    page = translator.get(f"{base_url}files/project/").content.decode()
    assert str(live_po) in page
    assert str(settings.REPO_LOCALE_DIR) not in page


def test_page_allows_assets_from_the_static_host(translator, base_url, live_po):
    page = translator.get(f"{base_url}files/project/x-wadgaris/0/").content.decode()
    assert "Content-Security-Policy" not in page
    assert "admin/rosetta/js/rosetta.js" in page


PATHS = [
    "files/project/",
    "files/project/x-wadgaris/0/",
    "files/project/x-wadgaris/0/download/",
    "translate/?from=a&to=b&text=c",
]


@pytest.mark.parametrize("path", PATHS)
def test_anonymous_visitors_must_sign_in(client, db, base_url, live_po, path):
    response = client.get(base_url + path)
    assert response.status_code == 302
    assert "/login/" in response.url


@pytest.mark.parametrize("path", PATHS)
def test_cms_editors_need_the_permission(client, db, settings, base_url, live_po, path):
    sign_in(client, "access_admin")
    response = client.get(base_url + path)
    assert response.status_code == 302
    assert response.url == f"/{settings.CMS_ADMIN_PATH}/"


def test_citizens_cannot_see_the_editor(client, db, base_url, live_po):
    sign_in(client, "edit_translations")
    assert client.get(base_url).status_code == 404


def test_menu_item_needs_the_permission(client, db, settings, base_url):
    home = f"/{settings.CMS_ADMIN_PATH}/"
    sign_in(client, "access_admin")
    assert base_url not in client.get(home).content.decode()
    user = get_user_model().objects.get(username="u")
    user.groups.get().permissions.add(
        Permission.objects.get(codename="edit_translations")
    )
    assert base_url in client.get(home).content.decode()


def test_website_text_can_be_edited(translator, base_url, live_po):
    save(translator, base_url, live_po, "search.empty", "Neujā")
    assert "Neujā" in translator.get(reverse("search")).content.decode()


@pytest.mark.parametrize(
    "key, broken, valid",
    [
        ("date.days_ago", "%(days)s x", "x %(count)s"),
        ("date.days_ago", "no number", "%(count)s x"),
        ("login.register_prompt", "no link", "x <a>y</a>"),
        ("nav.search", "<a>x</a>", "100%"),
    ],
)
def test_website_text_is_compared_to_its_default(
    translator, base_url, live_po, key, broken, valid
):
    response = save(translator, base_url, live_po, key, broken)
    assert "Not saved" in response.content.decode()
    assert polib.pofile(str(live_po)).find(key).msgstr != broken
    save(translator, base_url, live_po, key, valid)
    assert polib.pofile(str(live_po)).find(key).msgstr == valid


def test_default_text_is_shown_with_its_key(translator, base_url, live_po):
    page = translator.get(f"{base_url}files/project/x-wadgaris/0/?query=nav.search")
    assert "nav.search<br>Sagitis" in page.content.decode()


def test_edited_text_is_escaped(translator, base_url, live_po):
    save(translator, base_url, live_po, "search.empty", '<script>"100%"')
    template = engines["django"].from_string('{% text "search.empty" %}')
    assert template.render() == "&lt;script&gt;&quot;100%&quot;"
