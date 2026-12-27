from datetime import datetime, timezone

from django import template
from django.utils.html import conditional_escape, escape
from django.utils.safestring import mark_safe

from kmstca.text import text

register = template.Library()


@register.simple_tag(name="text")
def text_tag(key: str, url: str | None = None, **params) -> str:
    """Website text by key: {% text "nav.search" %}.

    Everything is escaped, except that the text may contain <b>…</b> and, when a
    url is given, <a>…</a> around the words that link to it.
    """
    # escape(), as conditional_escape() would do nothing: gettext marks its result as
    # safe because the key, written in a template, is.
    html = str(escape(text(key)))
    html = html.replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
    if url is not None:
        html = html.replace("&lt;a&gt;", '<a href="%(url)s">')
        html = html.replace("&lt;/a&gt;", "</a>")
        params["url"] = url
    if params:
        html %= {name: conditional_escape(value) for name, value in params.items()}
    return mark_safe(html)


@register.filter(is_safe=True, expects_localtime=True)
def oderian_date(value: datetime) -> str:
    return f"{value.day} {text(f'date.month_{value.month}')} {value.year}"


@register.filter(is_safe=True, expects_localtime=True)
def oderian_dateago(value: datetime) -> str:
    now = datetime.now(tz=timezone.utc)
    diff = now - value
    secs = int(diff.total_seconds())
    mins = int(secs // 60)
    hours = int(mins // 60)
    days = int(hours // 24)
    if secs < 60:
        return text("date.now")
    elif mins == 1:
        return text("date.minute_ago")
    elif mins < 60:
        return text("date.minutes_ago", count=mins)
    elif hours == 1:
        return text("date.hour_ago")
    elif hours < 24:
        return text("date.hours_ago", count=hours)
    elif days == 1:
        return text("date.day_ago")
    elif days < 15:
        return text("date.days_ago", count=days)
    else:
        return oderian_date(value)
