"""Reading and checking .po entries. Must not need Django: see merge.py."""

import copy
import subprocess

import polib


def format_errors(entry: polib.POEntry, metadata: dict) -> str:
    """What msgfmt finds wrong with an entry's placeholders, or "" if it's fine.

    A translation with e.g. %(nope)d where the original has %(min_length)d would
    raise an exception on every page that shows it.
    """
    entry = copy.copy(entry)
    entry.flags = [flag for flag in entry.flags if flag != "fuzzy"]  # else skipped
    entry.obsolete = False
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
