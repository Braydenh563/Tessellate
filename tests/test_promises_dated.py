"""A line added to an old note is dated from its own words or the edit that brought it, never from the note
(`ai/promises_dated.py`, `Ledger._read` in `ai/promises.py`; L-world-class-8550)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from tessellate.ai import promises, promises_read
from tessellate.ai.promises_dated import Dated
from tessellate.core.database import AuditLog, Entry, EntryRevision
from tests._clock import SUITE_NOW, pin_clock

OLD = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
EDIT = datetime(2026, 3, 4, 10, 0, tzinfo=UTC)
GUESS = "I reckon this takes 2 weeks."


def _dated(said: str, *, line: str | None = None, versions=(), written=OLD) -> date:
    dated = Dated(written, versions)
    dated.line(line if line is not None else said)
    return dated.of(said).date()


def test_a_sentence_takes_the_date_of_the_edit_that_brought_it():
    versions = [("Booked the plumber.", datetime(2026, 2, 1, tzinfo=UTC)), ("Booked the plumber.\nHe came.", EDIT)]
    assert _dated("Booked the plumber.", versions=versions) == OLD.date()
    assert _dated("He came.", versions=versions) == date(2026, 2, 1)
    assert _dated(GUESS, versions=versions) == EDIT.date()


def test_mended_spelling_keeps_its_date_and_another_number_does_not():
    versions = [("I rekcon this takes 2 weeks.", EDIT)]
    assert _dated(GUESS, versions=versions) == OLD.date()
    assert _dated("I reckon this takes 5 weeks.", versions=versions) == EDIT.date()


def test_markup_put_round_old_words_is_not_a_new_line():
    assert _dated("**I reckon** this takes 2 weeks.", versions=[(GUESS, EDIT)]) == OLD.date()


@pytest.mark.parametrize(
    ("line", "day"),
    [
        ("3 March: I reckon this takes 2 weeks.", date(2026, 3, 3)),
        ("- 3 March - I reckon this takes 2 weeks.", date(2026, 3, 3)),
        ("2026-02-10: I reckon this takes 2 weeks.", date(2026, 2, 10)),
        #: Still to come: a day being guessed about, not the day of writing.
        ("20 April: I reckon this takes 2 weeks.", EDIT.date()),
        ("Friday: I reckon this takes 2 weeks.", EDIT.date()),
    ],
)
def test_a_date_in_front_of_a_line_is_when_it_was_written(line, day):
    assert _dated(GUESS, line=line, written=EDIT) == day


def test_a_date_heading_dates_the_lines_under_it():
    dated = Dated(EDIT)
    dated.line("## 1 March")
    dated.line(GUESS)
    assert dated.of(GUESS).date() == date(2026, 3, 1)
    dated.line("## Shopping")
    assert dated.of(GUESS).date() == EDIT.date()


def test_a_diary_in_one_note_dates_each_guess_from_its_own_day():
    lines = promises_read.read_note(f"## 1 February\n{GUESS}\n## 1 March\nI reckon that takes 2 weeks.", EDIT)
    assert [line.due for line in lines if line.kind == "guesses"] == [date(2026, 2, 15), date(2026, 3, 15)]


@pytest.fixture()
def edited(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)

    def add(before: list[tuple[str, float]], now: str, **fields) -> Entry:
        """A 30 day old note: `(text, how many days ago it was replaced)` for each version, then what it says now."""
        entry = Entry(content=now, created_at=SUITE_NOW - timedelta(days=30), edited_at=SUITE_NOW - timedelta(days=before[-1][1]), **fields)
        session.add(entry)
        session.flush()
        for text, ago in before:
            session.add(EntryRevision(entry_id=entry.id, content=text, created_at=SUITE_NOW - timedelta(days=ago)))
        session.commit()
        return entry

    return add


def _due(client) -> list[str]:
    return [one["quote"] for one in client.get("/promises").json()["guesses"]["due"]]


def test_a_guess_added_today_to_an_old_note_is_not_due_yet(client, edited):
    edited([("Booked the plumber.", 0)], f"Booked the plumber.\n{GUESS}")
    assert _due(client) == []


def test_a_guess_that_was_there_from_the_start_is_still_due(client, edited):
    edited([(GUESS, 0)], f"{GUESS}\nBooked the plumber.")
    assert _due(client) == [GUESS]


def test_a_guess_added_long_enough_ago_is_due(client, edited):
    edited([("Booked the plumber.", 20)], f"Booked the plumber.\n{GUESS}")
    assert _due(client) == [GUESS]


def test_an_edit_made_since_the_last_look_is_seen(client, session, edited):
    entry = edited([("Booked the plumber.", 20)], f"Booked the plumber.\n{GUESS}")
    assert _due(client) == [GUESS]
    entry.content = "Booked the plumber.\nI reckon this takes 3 weeks."
    entry.edited_at = SUITE_NOW
    session.add(EntryRevision(entry_id=entry.id, content=f"Booked the plumber.\n{GUESS}", created_at=SUITE_NOW))
    session.commit()
    assert _due(client) == []


def test_a_promise_added_today_to_an_old_note_runs_from_today(client, session, edited):
    entry = edited([("Lunch with Priya.", 0)], "Lunch with Priya.\nI told Priya I'd send her the scope tomorrow.")
    assert entry.created_at < SUITE_NOW - timedelta(days=20)
    assert [one.due for one in promises.Ledger(session).promises] == [(SUITE_NOW + timedelta(days=1)).date()]


def test_an_edit_older_than_the_kept_versions_is_found_in_the_log(client, session, edited):
    from tessellate.entry import manager

    kept = [(f"Booked the plumber.\n{GUESS}\nVisit {n}.", 9 - n / 10) for n in range(manager.MAX_REVISIONS)]
    entry = edited(kept, f"Booked the plumber.\n{GUESS}\nDone.")
    session.add(
        AuditLog(
            action="revised", entity_type="entry", entity_id=entry.id, created_at=SUITE_NOW - timedelta(days=10),
            payload={"before": {"content": "Booked the plumber."}},
        )
    )
    session.commit()
    assert _due(client) == []


def test_nothing_of_an_edited_private_note_is_asked(client, edited):
    edited([("Booked the plumber.", 20)], f"Booked the plumber.\n{GUESS}", is_private=True)
    assert _due(client) == []
