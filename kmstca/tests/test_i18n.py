import ast
from pathlib import Path

import django
import pytest
from django.urls import reverse
from django.utils import translation
from wagtail.models import Locale

from translations.catalogue import is_key


def test_public_site_runs_in_oderian(client, db):
    response = client.get(reverse("citizenship:login"))
    assert response.status_code == 200
    assert translation.get_language() == "x-wadgaris"


@pytest.mark.parametrize("setting", ["CMS_ADMIN_PATH", "GOV_ADMIN_PATH"])
def test_admin_portals_run_in_english(client, db, settings, setting):
    response = client.get(f"/{getattr(settings, setting)}/login/")
    assert response.status_code == 200
    assert '<html lang="en"' in response.content.decode()


def test_admin_override_does_not_leak(client, db, settings):
    client.get(f"/{settings.GOV_ADMIN_PATH}/login/")
    assert translation.get_language() == "x-wadgaris"


def _msgids(po_path: Path) -> set[str]:
    """Singular msgids in a .po file (enough for matching, not a full parser)."""
    ids, current, in_msgid = set(), None, False
    for line in po_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("msgid "):
            current, in_msgid = ast.literal_eval(line[6:]), True
        elif in_msgid and line.startswith('"'):
            current += ast.literal_eval(line)
        else:
            if in_msgid and current:
                ids.add(current)
            in_msgid = False
    if in_msgid and current:
        ids.add(current)
    return ids


def test_overrides_match_django_messages(settings):
    """Every translated msgid must exist in Django, or it silently does nothing.

    Catches typos (e.g. straight vs curly apostrophes) and messages Django
    reworded in an upgrade.
    """
    django_dir = Path(django.__file__).parent
    known = set().union(
        *(_msgids(p) for p in django_dir.glob("**/locale/en/LC_MESSAGES/django.po"))
    )
    ours = set().union(
        *(_msgids(p) for p in Path(settings.BASE_DIR, "locale").glob("**/*.po"))
    )
    ours = {msgid for msgid in ours if not is_key(msgid)}  # see test_text.py
    assert ours, "no Django overrides found"
    assert sorted(ours - known) == []


def test_default_wagtail_locale_is_oderian(db):
    assert Locale.get_default().language_code == "x-wadgaris"
