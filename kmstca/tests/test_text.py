import re
from html.parser import HTMLParser
from pathlib import Path

import polib
import pytest
from django.conf import settings
from django.template import engines
from django.urls import reverse
from django.utils import translation

from kmstca.models import SiteSettings
from kmstca.text import text
from news.constants import NewsCategory
from translations.catalogue import is_key

ROOT = Path(settings.BASE_DIR)
APPS = ["citizenship", "home", "infodesk", "kmstca", "news", "search"]
STAFF_TEMPLATES = {"registration_letters.html"}
# Keys that the code puts together
BUILT = {
    *(f"date.month_{month}" for month in range(1, 13)),
    *(f"news.category.{category.value}" for category in NewsCategory),
    *(f"inactive.status_{s}" for s in ("deceased", "renounced", "revoked")),
}


def templates():
    return [path for app in APPS for path in (ROOT / app).glob("templates/**/*.html")]


def catalogue():
    po = polib.pofile(str(ROOT / "locale/x_Wadgaris/LC_MESSAGES/django.po"))
    return {entry.msgid: entry.msgstr for entry in po if is_key(entry.msgid)}


def test_keys_in_use_match_the_catalogue():
    """A key that isn't in the catalogue would be shown to visitors as it is."""
    used = set(BUILT)
    for path in templates():
        used |= set(re.findall(r'{% text "([^"]+)"', path.read_text("utf-8")))
    for app in APPS:
        for path in (ROOT / app).glob("**/*.py"):
            if "tests" not in path.parts:
                source = path.read_text("utf-8")
                used |= set(re.findall(r'\btext(?:_lazy)?\(\s*"([^"]+)"', source))
    used.discard("inactive.status_")  # completed with the status, see BUILT
    known = catalogue()
    assert sorted(used - known.keys()) == []
    assert sorted(known.keys() - used) == []
    assert [key for key, value in known.items() if not value] == []


class VisibleText(HTMLParser):
    ATTRIBUTES = {"alt", "aria-label", "placeholder", "title", "data-open"}

    def __init__(self):
        super().__init__()
        self.found, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("style", "script")
        self.found += [value for name, value in attrs if name in self.ATTRIBUTES]

    def handle_endtag(self, tag):
        self.skip -= tag in ("style", "script")

    def handle_data(self, data):
        if not self.skip:
            self.found.append(data)


@pytest.mark.parametrize("path", templates(), ids=lambda path: path.name)
def test_no_text_is_written_in_public_templates(path):
    if path.name in STAFF_TEMPLATES:
        pytest.skip("for staff, in English")
    source = path.read_text("utf-8")
    source = re.sub(r"{% comment %}.*?{% endcomment %}", "", source, flags=re.S)
    source = re.sub(r"{% block body_class %}.*?{% endblock %}", "", source)
    source = re.sub(r"{%.*?%}|{#.*?#}", "", source, flags=re.S)
    source = re.sub(r"{{.*?}}", "x", source)  # also used as tag names
    parser = VisibleText()
    parser.feed(source)
    words = " ".join(filter(None, parser.found)).replace("kmst.ca", "")
    assert [w for w in re.findall(r"[^\W\d_]{2,}", words) if set(w) != {"x"}] == []


def test_text_is_oderian_while_the_cms_is_english():
    with translation.override("en"):
        assert text("nav.search") == "Sagitis"
        assert str(NewsCategory.WORLD.label) == "Ardā"
        assert translation.get_language() == "en"


def render(source, **context):
    return engines["django"].from_string(source).render(context)


def test_tag_escapes_values_and_keeps_allowed_tags():
    html = render(
        '{% text "login.signed_in_as" username=name %}', name="<b>x</b> %(url)s"
    )
    assert "<b>&lt;b&gt;x&lt;/b&gt; %(url)s</b>" in html


def test_tag_links_the_marked_words():
    html = render('{% text "register.login_prompt" url=url %}', url='/a?b="c"%20')
    assert '<a href="/a?b=&quot;c&quot;%20">Enbina</a>' in html


def test_no_keys_are_shown(client, db):
    pages = ["/", reverse("search"), reverse("search") + "?iskatis=zzz", "/nope/"]
    pages += [reverse("citizenship:login"), reverse("citizenship:register")]
    for url in pages:
        html = client.get(url).content.decode()
        shown = set(re.findall(r"[a-z_]+\.[a-z0-9_]+", html))
        assert not shown & catalogue().keys(), url


def test_server_error_page_renders_without_a_request():
    html = engines["django"].get_template("500.html").render()
    assert "Nēlam esti qad weirē" in html


def test_passages_come_from_the_site_settings(client, db):
    url = reverse("citizenship:register")
    defaults = SiteSettings()
    html = client.get(url).content.decode()
    assert defaults.register_intro in html
    assert defaults.register_help in html
    assert defaults.banner_domain_text in html

    from wagtail.models import Site

    site_settings = SiteSettings.for_site(Site.objects.get(is_default_site=True))
    site_settings.register_intro = "Neujā <i>\nsecond line"
    site_settings.save()
    html = client.get(url).content.decode()
    assert "Neujā &lt;i" in html
    assert "<br>second line" in html
