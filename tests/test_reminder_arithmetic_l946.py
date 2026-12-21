"""L-chat-946: relative phrases resolve against the event's or the reminder's own date.

"the day before" a dated note offers that date minus a day and asks the time; a day-only move keeps the reminder's time of
day; "snooze by a week" adds to the due time. Clock: Monday 21 December 2026, 16:57."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Reminder
from tessellate.entry import manager

from tests.test_parity_acts_1110 import card_of, stream

NOW = datetime(2026, 12, 21, 16, 57)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    from tests._clock import pin_clock

    pin_clock(monkeypatch, NOW)


def _remind(session, text, due):
    session.add(Reminder(text=text, due_at=due))
    session.commit()


def test_the_day_before_offers_the_notes_date_less_a_day_and_asks_the_time(client, session):
    #: A reminder never guesses a clock time (L99): the day is settled from the note, the time is asked.
    manager.create_entry(session, "# Jess's party\n\nJess's party is on 2 January 2027.", category_name="Life")
    session.commit()
    out = stream(client, "remind me about jess's party the day before")
    assert not [e for e in out.get("act", []) if e.get("steps")]
    assert "1 January" in out["text"] and "What time" in out["text"] and out["text"].endswith("?"), out["text"]


def test_the_day_before_a_thing_with_no_date_asks_when(client, session):
    manager.create_entry(session, "# Jess's party\n\nBring a cake.", category_name="Life")
    session.commit()
    out = stream(client, "remind me about jess's party the day before")
    assert not [e for e in out.get("act", []) if e.get("steps")]
    assert "jess" in out["text"].lower() and out["text"].endswith("?")


def test_a_day_only_move_keeps_the_time_of_day(client, session):
    _remind(session, "Cake", datetime(2026, 12, 22, 10, 0))
    step = card_of(stream(client, "move the cake reminder to monday"))["steps"][0]
    assert step["arguments"]["due_at"].startswith("2026-12-28T10:00")


def test_a_move_with_a_clock_takes_the_clock(client, session):
    _remind(session, "Cake", datetime(2026, 12, 22, 10, 0))
    step = card_of(stream(client, "move the cake reminder to monday at 3pm"))["steps"][0]
    assert step["arguments"]["due_at"].startswith("2026-12-28T15:00")


def test_snooze_by_a_week_adds_to_the_due_time(client, session):
    _remind(session, "Rent", datetime(2026, 12, 26, 9, 0))
    step = card_of(stream(client, "snooze the rent reminder by a week"))["steps"][0]
    assert step["arguments"]["due_at"].startswith("2027-01-02T09:00")


def test_snooze_for_hours_still_counts_from_now(client, session):
    _remind(session, "Rent", datetime(2026, 12, 26, 9, 0))
    step = card_of(stream(client, "snooze the rent reminder for 2 hours"))["steps"][0]
    assert step["arguments"]["due_at"].startswith("2026-12-21T18:57")
