"""Which notes each commit wrote (`core/write_counts.notes_written_since`), and the reader that reads only those again
(`ai/moved_on.ledger`): what it holds is what the database has, whichever way a note was written."""

from __future__ import annotations

import pytest
from sqlalchemy import text, update

from tessellate.ai import moved_on
from tessellate.core import text_memo, write_counts
from tessellate.core.database import WRITTEN_MODELS, Entry, note_commit, notes_written_since, writes
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

OLD = "Meeting with Priya, booking flow\n\nLaunch is 2 October"
NEW = "Priya rang, launch has to be 23 September now, the clinic opens a second room."


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    text_memo.forget()


def _note(session, content: str) -> Entry:
    entry = manager.create_entry(session, content)
    session.commit()
    return entry


def _pairs(ledger) -> list[tuple]:
    return [(c.kind, c.was.note, c.was.said, c.now.note, c.now.said) for c in ledger.changes]


def _same_as_read_whole(session) -> list[tuple]:
    kept = _pairs(moved_on.ledger(session))
    assert kept == _pairs(moved_on.Ledger(moved_on._book(moved_on._read(session))))
    return kept


def test_a_commit_names_the_notes_it_wrote(session):
    one, two = _note(session, "One"), _note(session, "Dentist on 3 March")
    at = note_commit()
    assert notes_written_since(at) == set()
    one.content = "One, again"
    session.commit()
    assert notes_written_since(at) == {one.id}
    manager.record_dates(session, two)
    session.commit()
    assert notes_written_since(at) == {one.id, two.id}


def test_a_rolled_back_write_names_nothing(session):
    one = _note(session, "One")
    at = note_commit()
    one.content = "Dropped"
    session.flush()
    session.rollback()
    session.commit()
    assert notes_written_since(at) == set()


def test_a_bulk_write_that_does_not_say_which_names_none(session):
    one = _note(session, "One")
    at = note_commit()
    session.execute(update(Entry).where(Entry.id == one.id).values(content="Eggs"))
    session.commit()
    assert notes_written_since(at) is None
    assert notes_written_since(note_commit()) == set()


def test_a_reader_too_far_behind_is_told_so(session, monkeypatch):
    one = _note(session, "One")
    at = note_commit()
    for number in range(write_counts._KEPT_COMMITS + 1):
        one.content = f"One {number}"
        session.commit()
    assert notes_written_since(at) is None


def test_a_savepoint_let_go_is_not_yet_a_commit(session):
    one = _note(session, "One")
    at, before = note_commit(), writes(Entry)
    with session.begin_nested():
        one.content = "Two"
    assert session.info.get(WRITTEN_MODELS), "nothing is on disk yet, so nothing may be remembered of it"
    assert notes_written_since(at) == set()
    held = writes(Entry)
    session.commit()
    assert writes(Entry) > held > before
    assert notes_written_since(at) == {one.id}


def test_the_ledger_follows_every_way_a_note_changes(session):
    old = _note(session, OLD)
    assert _same_as_read_whole(session) == []
    new = _note(session, NEW)
    assert len(_same_as_read_whole(session)) == 1
    new.content = "Priya rang about the clinic."
    session.commit()
    assert _same_as_read_whole(session) == []
    new.content = NEW
    session.commit()
    assert len(_same_as_read_whole(session)) == 1
    old.is_private = True
    session.commit()
    assert _same_as_read_whole(session) == []
    old.is_private = False
    session.commit()
    assert len(_same_as_read_whole(session)) == 1
    new.source_url = "https://example.com"
    session.commit()
    assert _same_as_read_whole(session) == []
    new.source_url = None
    session.commit()
    session.execute(update(Entry).where(Entry.id == old.id).values(is_deleted=True))
    session.commit()
    assert _same_as_read_whole(session) == []


def test_a_write_nobody_told_of_has_the_notes_read_again(session):
    old = _note(session, OLD)
    _note(session, NEW)
    assert len(moved_on.ledger(session).changes) == 1
    session.execute(text("UPDATE entries SET content = 'Milk' WHERE id = :id"), {"id": old.id})
    session.commit()
    assert _same_as_read_whole(session) == []


def test_only_the_note_written_is_read_again(session, monkeypatch):
    _note(session, OLD)
    moved_on.ledger(session)
    asked: list = []
    read = moved_on._read
    monkeypatch.setattr(moved_on, "_read", lambda s, only=None: asked.append(only) or read(s, only))
    new = _note(session, NEW)
    assert len(moved_on.ledger(session).changes) == 1
    assert asked == [[new.id]]
