"""Characterisation of routes_settings_transfer._import_directory_files (complexity seed L-world-class-916):
the counts, the run's result line, the activity log and the stale-index mark for each kind of file."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tessellate.api import routes_settings_transfer as rst
from tessellate.core import deps
from tessellate.core.database import Entry
from tessellate.core.database_models_more import AuditLog


class _Run:
    def __init__(self):
        self.result = None
        self.failed = None

    def fail(self, message):
        self.failed = message


@pytest.fixture()
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.setenv("USERPROFILE", str(path))
    stale = []
    monkeypatch.setattr(deps, "mark_index_stale", lambda n: stale.append(n))
    return path, stale


def _go(folder):
    run = _Run()
    rst._import_directory_files(str(folder), run)
    return run


def _notes(session):
    return {e.content: e for e in session.scalars(select(Entry))}


def test_a_folder_outside_home_fails_the_run(app_state, home, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    run = _go(outside)
    assert run.failed == "That folder is not inside your home folder or the data folder." and run.result is None


def test_an_empty_folder_says_so_and_logs_nothing(app_state, session, home):
    folder = home[0] / "v"
    folder.mkdir()
    run = _go(folder)
    assert run.result == "no markdown files found in that folder" and home[1] == []
    assert not list(session.scalars(select(AuditLog).where(AuditLog.entity_type == "data")))


def test_each_kind_of_file_is_counted(app_state, session, home, monkeypatch):
    folder = home[0] / "v"
    (folder / "sub").mkdir(parents=True)
    monkeypatch.setattr(rst, "MAX_IMPORT_BYTES", 70)
    (folder / "one.md").write_text("first note", encoding="utf-8")
    (folder / "sub" / "two.md").write_text("---\ncategory: Work\ntags: [a, b]\n---\nsecond note", encoding="utf-8")
    (folder / "blank.md").write_text("---\ncategory: X\n---\n   \n", encoding="utf-8")
    (folder / "big.md").write_text("x" * 100, encoding="utf-8")
    run = _go(folder)
    assert run.result == "imported 2 notes from a folder, skipped 2"
    assert home[1] == [2]
    notes = _notes(session)
    assert set(notes) == {"first note", "second note"}
    assert notes["second note"].source_path == "sub/two.md" and notes["second note"].user_filed is True
    assert notes["first note"].source_path == "one.md" and not notes["first note"].user_filed
    log = list(session.scalars(select(AuditLog).where(AuditLog.entity_type == "data")))[-1]
    assert log.action == "imported" and "2" in (log.detail or "")


def test_a_second_run_counts_what_is_already_in(app_state, session, home):
    folder = home[0] / "v"
    folder.mkdir()
    (folder / "one.md").write_text("only note", encoding="utf-8")
    assert _go(folder).result == "imported 1 note from a folder"
    again = _go(folder)
    assert again.result == "imported 0 notes from a folder, 1 already in"
    assert home[1] == [1] and len(_notes(session)) == 1


def test_only_skips_still_log_and_do_not_mark_the_index(app_state, session, home):
    folder = home[0] / "v"
    folder.mkdir()
    (folder / "blank.md").write_text("   ", encoding="utf-8")
    run = _go(folder)
    assert run.result == "imported 0 notes from a folder, skipped 1" and home[1] == []
    assert list(session.scalars(select(AuditLog).where(AuditLog.entity_type == "data")))


def test_an_unreadable_file_is_skipped_and_the_rest_still_come_in(app_state, session, home):
    folder = home[0] / "v"
    folder.mkdir()
    (folder / "good.md").write_text("good note", encoding="utf-8")
    (folder / "bad.md").write_bytes(b"\xff\xfe\x00bad bytes")
    run = _go(folder)
    assert run.result == "imported 1 note from a folder, skipped 1"
    assert set(_notes(session)) == {"good note"}


def test_a_failing_file_keeps_the_source_path_of_the_note_before_it(app_state, session, home, monkeypatch):
    #: L-world-class-922: the rollback for a bad file used to discard the earlier note's uncommitted source_path.
    folder = home[0] / "v"
    folder.mkdir()
    (folder / "a.md").write_text("alpha note", encoding="utf-8")
    (folder / "b.md").write_text("beta note", encoding="utf-8")
    real = rst.manager.create_entry
    calls = []

    def flaky(sess, content, *a, **k):
        calls.append(content)
        if len(calls) == 2:  # whichever file the walk reaches second
            raise RuntimeError("boom")
        return real(sess, content, *a, **k)

    monkeypatch.setattr(rst.manager, "create_entry", flaky)
    monkeypatch.setattr(deps, "store_quietly", lambda s, e: False)  # an unavailable embedder commits nothing
    run = _go(folder)
    assert run.result == "imported 1 note from a folder, skipped 1"
    session.expire_all()
    (note,) = _notes(session).values()
    assert note.source_path == ("a.md" if note.content == "alpha note" else "b.md")
