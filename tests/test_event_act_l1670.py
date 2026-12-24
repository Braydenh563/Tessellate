"""L-chat-1670: "add an event dentist Friday 3pm" is an act with no model: a card, Confirm sets a Reminder of
kind event, Undo bins it. Fixed clock: Thursday 12 November 2026, 10:00."""

from __future__ import annotations

import datetime as dt

from tessellate.ai import acts
from tessellate.core.database import Reminder

NOW = dt.datetime(2026, 11, 12, 10, 0)


def test_event_sentence_reads_as_the_event_act():
    got = acts.parse("add an event dentist Friday 3pm", NOW)
    assert got["intent"] == "event" and got["text"].lower().startswith("dentist")
    assert got["due_at"] == dt.datetime(2026, 11, 13, 15, 0)


def test_event_without_a_time_asks_when(session):
    got = acts.parse("add an event dentist", NOW)
    assert got["intent"] == "event"
    assert "when" in acts.preview(session, got)["line"].lower()


def test_confirm_makes_an_event_and_undo_bins_it(session):
    card = acts.preview(session, acts.parse("add a calendar event Dentist on Friday at 3pm", NOW))["card"]
    assert card["steps"][0]["name"] == "add_event" and "event" in card["label"].lower()
    done = acts.run(session, card["steps"], [])
    assert done["ok"]
    row = session.query(Reminder).one()
    assert row.kind == "event" and row.due_at.hour == 15
    acts.run(session, done["undo"], [])
    session.expire_all()
    assert session.query(Reminder).filter(Reminder.deleted_at.is_(None)).count() == 0
