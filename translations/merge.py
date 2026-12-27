"""Merge the repository's translations into the live, editable ones.

    python -m translations.merge REPO_DIR LIVE_DIR

Runs before the site starts. LIVE_DIR is on a persistent volume and is what the
translation editor writes to. The repository provides the messages and their
default translations; anything edited on the live site wins over them.

To tell an edit from an old default, the repository file merged last time is kept
next to the live one as django.base.po. So a correction made in the repository
still gets through, unless that same message was edited on the site.

Runs without Django, and never fails: a problem is logged and the site falls back
to the repository's translations rather than not starting.
"""

import logging
import os
import sys
from pathlib import Path

import polib

from translations.catalogue import format_errors

logger = logging.getLogger("translations.merge")


def _key(entry: polib.POEntry):
    return entry.msgctxt, entry.msgid, entry.msgid_plural


def _value(entry: polib.POEntry):
    plurals = tuple(sorted(entry.msgstr_plural.items()))
    return entry.msgstr, plurals, entry.fuzzy


def _has_text(entry: polib.POEntry) -> bool:
    return bool(entry.msgstr or any(entry.msgstr_plural.values()))


def _load(path: Path) -> polib.POFile:
    return polib.pofile(str(path), encoding="utf-8")


def merge(repo: polib.POFile, live: polib.POFile, base: polib.POFile) -> polib.POFile:
    """Update repo in place with the edits made in live since base."""
    defaults = {_key(e): _value(e) for e in base}
    edits = {
        _key(e): e for e in live if _has_text(e) and _value(e) != defaults.get(_key(e))
    }
    for entry in repo:
        edit = edits.pop(_key(entry), None)
        if edit is None:
            continue
        if errors := format_errors(edit, repo.metadata, default=entry):
            logger.warning("Ignoring broken edit of %r: %s", entry.msgid, errors)
            continue
        entry.msgstr = edit.msgstr
        entry.msgstr_plural = edit.msgstr_plural
        entry.flags = [f for f in entry.flags if f != "fuzzy"]
        if edit.fuzzy:
            entry.flags.append("fuzzy")
    # Keep edits of messages that are gone, in case the message comes back.
    for edit in edits.values():
        edit.obsolete = True
        repo.append(edit)
    return repo


def _write(path: Path, save) -> None:
    """Replace path in one step, so a crash can't leave half a file."""
    temporary = path.with_name(path.name + ".tmp")
    save(str(temporary))
    os.replace(temporary, path)


def merge_file(repo_path: Path, live_path: Path) -> None:
    base_path = live_path.with_name("django.base.po")
    live_path.parent.mkdir(parents=True, exist_ok=True)
    live, base = polib.POFile(), polib.POFile()
    if live_path.exists():
        try:
            live = _load(live_path)
        except (OSError, UnicodeDecodeError):
            broken = live_path.with_name("django.broken.po")
            logger.exception("Unreadable live translations; moved to %s", broken)
            os.replace(live_path, broken)
        if base_path.exists():
            base = _load(base_path)

    merged = merge(_load(repo_path), live, base)
    _write(live_path, merged.save)
    _write(live_path.with_suffix(".mo"), merged.save_as_mofile)
    # Last, so that an interrupted run is simply repeated.
    _write(base_path, _load(repo_path).save)


def merge_all(repo_dir: Path, live_dir: Path) -> None:
    for repo_path in sorted(repo_dir.glob("*/LC_MESSAGES/django.po")):
        try:
            merge_file(repo_path, live_dir / repo_path.relative_to(repo_dir))
            logger.info("Merged %s into %s", repo_path, live_dir)
        except Exception:
            logger.exception("Could not merge %s", repo_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    merge_all(Path(sys.argv[1]), Path(sys.argv[2]))
