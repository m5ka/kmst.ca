import polib
import pytest

from translations.merge import merge_all

PO = "x_Wadgaris/LC_MESSAGES/django.po"
HEADER = (
    'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n'
    '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"\n\n'
)


@pytest.fixture
def dirs(tmp_path):
    return tmp_path / "repo", tmp_path / "live"


def write(directory, **entries):
    path = directory / PO
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        HEADER
        + "\n".join(
            f'#, python-format\nmsgid "{msgid}"\nmsgstr "{msgstr}"\n'
            for msgid, msgstr in entries.items()
        ),
        encoding="utf-8",
    )


def edit(live, msgid, msgstr):
    po = polib.pofile(str(live / PO))
    po.find(msgid).msgstr = msgstr
    po.save()


def read(live, suffix=".po"):
    path = (live / PO).with_suffix(suffix)
    po = polib.pofile(str(path)) if suffix == ".po" else polib.mofile(str(path))
    return {e.msgid: e.msgstr for e in po if not e.obsolete}


def test_first_run_copies_the_repository(dirs):
    write(dirs[0], a="ā")
    merge_all(*dirs)
    assert read(dirs[1]) == read(dirs[1], ".mo") == {"a": "ā"}


def test_edits_win_and_other_changes_get_through(dirs):
    repo, live = dirs
    write(repo, edited="1", corrected="1", cleared="1")
    merge_all(repo, live)
    edit(live, "edited", "mine")
    edit(live, "cleared", "")
    write(repo, edited="2", corrected="2", cleared="2", new="2")
    expected = {"edited": "mine", "corrected": "2", "cleared": "2", "new": "2"}
    for _ in range(2):  # restarting changes nothing
        merge_all(repo, live)
        assert read(live) == read(live, ".mo") == expected


def test_edit_survives_message_disappearing_and_returning(dirs):
    repo, live = dirs
    write(repo, a="1", b="1")
    merge_all(repo, live)
    edit(live, "a", "mine")
    write(repo, b="1")
    merge_all(repo, live)
    merge_all(repo, live)
    assert read(live) == read(live, ".mo") == {"b": "1"}
    write(repo, a="1", b="1")
    merge_all(repo, live)
    assert read(live) == {"a": "mine", "b": "1"}


def test_broken_edit_is_ignored(dirs):
    repo, live = dirs
    write(repo, **{"has %(n)d": "1 %(n)d"})
    merge_all(repo, live)
    edit(live, "has %(n)d", "mine %(nope)d")
    merge_all(repo, live)
    assert read(live) == {"has %(n)d": "1 %(n)d"}


def test_unreadable_live_file_does_not_stop_the_site(dirs):
    repo, live = dirs
    write(repo, a="1")
    merge_all(repo, live)
    (live / PO).write_text("not a po file")
    merge_all(repo, live)
    assert read(live) == {"a": "1"}
    assert (live / PO).with_name("django.broken.po").read_text() == "not a po file"


def test_broken_edit_of_website_text_is_ignored(dirs):
    repo, live = dirs
    write(repo, **{"date.ago": "%(count)s ago"})
    # Keys aren't flagged as python-format in the real catalogue either
    path = repo / PO
    path.write_text(path.read_text().replace("#, python-format\n", ""))
    merge_all(repo, live)
    edit(live, "date.ago", "%(nope)s ago")
    merge_all(repo, live)
    assert read(live) == {"date.ago": "%(count)s ago"}
    edit(live, "date.ago", "ago %(count)s")
    merge_all(repo, live)
    assert read(live) == {"date.ago": "ago %(count)s"}
