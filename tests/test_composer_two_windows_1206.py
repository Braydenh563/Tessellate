"""L-chat-371, from the owner's notebook (2026-12-06): "what did I do last
week? or the week before?" was answered "One note falls last week" with one
note written 4 August, said "about yesterday", and the week before was never
answered. A two-window question answers each window, Monday to Sunday; a note
is in a window by its own day, or by a time word read against the day it was
written, never against the day it was last saved.

Fixed clock: Monday 7 December 2026, 10:00. Last week is 30 November to
6 December; the week before is 23 to 29 November.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer_intent
from tessellate.core import clock
from tessellate.core.database import EntryDate
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 7, 10, 0)
TODAY = NOW.date()
ASKED = "what did I do last week? or the week before?"
LAST = (date(2026, 11, 30), date(2026, 12, 6))
BEFORE = (date(2026, 11, 23), date(2026, 11, 29))


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)


def _note(session, content: str, made: str, saved: str | None = None):
    """A note written on `made`; `saved` is a later save that read its dates again (an edit or a re-file)."""
    entry = manager.create_entry(session, content)
    entry.created_at = datetime.fromisoformat(made)
    entry.updated_at = datetime.fromisoformat(saved or made)
    session.commit()
    manager.record_dates(session, entry, now=entry.created_at)
    if saved:
        manager.record_dates(session, entry)
    session.commit()
    return entry


@pytest.fixture
def owner(session):
    _note(session, "Run\n\nFive kilometres along the river.", "2026-12-02T07:00")
    _note(session, "Golf\n\nNine holes with Dad.", "2026-11-25T10:00")
    #: Written 4 August and saved again yesterday: its "today" is 4 August.
    return _note(session, "Today I went to the beach with Sam.", "2026-08-04T09:00", saved="2026-12-06T09:00")


@pytest.mark.parametrize("asked, second", [
    (ASKED, BEFORE),
    ("what did I do last week or the week before last", BEFORE),
    ("what did I write last week and the week before", BEFORE),
    ("what did I do this week and last week", LAST),
])
def test_two_windows_are_both_read(asked, second):
    plan = composer_intent.plan(asked, TODAY)
    assert plan.kind == "recall" and len(plan.windows) == 2, plan
    assert plan.windows[1][:2] == second, plan.windows
    assert plan.window == (min(w[0] for w in plan.windows), max(w[1] for w in plan.windows)), plan


def test_one_window_is_one(owner):
    assert composer_intent.plan("what did I do last week", TODAY).windows == []


def test_a_time_word_is_read_against_the_day_the_note_was_written(session, owner):
    """Saved again yesterday, the note's "today" is still the day it was written."""
    days = [row.at.date() for row in session.query(EntryDate).filter(EntryDate.entry_id == owner.id)]
    assert days == [date(2026, 8, 4)], days


def test_both_windows_are_answered(client, owner):
    said = _ask(client, ASKED, history=[])["text"]
    assert "Run" in said and "Golf" in said, said
    assert said.index("Run") < said.index("Golf"), said
    assert "last week" in said.lower() and "the week before, 23 to 29 November" in said, said
    #: The August note is in neither week.
    assert "beach" not in said and "yesterday" not in said and "falls" not in said, said


def test_the_chips_follow_the_asked_weeks(client, owner):
    events = _ask(client, ASKED, history=[])
    asks = [s for e in events.get("suggestions", []) for s in e.get("questions") or e.get("suggestions") or []]
    asks += [str(n) for e in events.get("grounding", []) for n in e.get("next") or []]
    asks += [a for e in events.get("offer", []) for a in (e.get("offer") or {}).get("asks") or []]
    for chip in asks:
        assert "July" not in chip and "August" not in chip and "11 November" not in chip, asks


def test_two_empty_windows_are_both_said(client, session):
    _note(session, "Lecture\n\nWeek 13 lecture.", "2026-11-11T10:00")
    said = _ask(client, ASKED, history=[])["text"]
    assert "last week or the week before" in said.lower() and "11 November" in said, said
