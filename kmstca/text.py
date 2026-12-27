"""The website's own text, kept in locale/ and editable in the CMS.

Text is looked up by key, e.g. "nav.search", so that the wording can change
without touching the code. Use the {% text %} tag in templates, text() in code, and
text_lazy() for anything evaluated at import, such as form labels.
"""

from django.conf import settings
from django.utils import translation
from django.utils.functional import lazy


def text(key: str, **params) -> str:
    """The text for a key, always in the website's language.

    The CMS runs in English but also renders website pages (previews) and labels
    (news categories), so the active language can't be relied on.
    """
    with translation.override(settings.LANGUAGE_CODE):
        message = translation.gettext(key)
    return message % params if params else message


text_lazy = lazy(text, str)
