"""Reading and checking .po entries. Must not need Django: see merge.py."""

import copy
import re
import subprocess

import polib

KEY = re.compile(r"^[a-z_]+(\.[a-z0-9_]+)+$")
TAG = re.compile(r"</?[ab]>")


def is_key(msgid: str) -> bool:
    """Whether this is the site's own text ("nav.search"), not a Django message."""
    return bool(KEY.match(msgid))


def format_errors(
    entry: polib.POEntry, metadata: dict, default: polib.POEntry | None = None
) -> str:
    """What's wrong with an entry's placeholders and tags, or "" if it's fine.

    A translation with e.g. %(nope)d where the original has %(min_length)d would
    raise an exception on every page that shows it.

    The site's own text is identified by a key, which says nothing about its
    placeholders, so it is compared to its default from the repository instead.
    """
    entry = copy.copy(entry)
    entry.flags = [flag for flag in entry.flags if flag != "fuzzy"]  # else skipped
    entry.obsolete = False
    if is_key(entry.msgid):
        if default is None or not entry.msgstr:
            return ""
        if sorted(TAG.findall(entry.msgstr)) != sorted(TAG.findall(default.msgstr)):
            return "the <a> or <b> tags differ"
        if "%(" not in default.msgstr:
            return ""  # shown as it is, so even a stray % is harmless
        entry.msgid = default.msgstr
        entry.flags.append("python-format")
    po = polib.POFile()
    po.metadata = dict(metadata)
    po.append(entry)
    result = subprocess.run(
        ["msgfmt", "--check-format", "-o", "/dev/null", "-"],
        input=str(po),
        capture_output=True,
        encoding="utf-8",
    )
    return result.stderr.strip() if result.returncode else ""
