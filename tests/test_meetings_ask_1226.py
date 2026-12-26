"""When a meeting is, who was in it and what it left open, asked for in Ask and Chat, with no model."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import meetings_ask, parity_reads
from tests._clock import pin_clock

NOW = datetime(2026, 12, 24, 10, 30)


@pytest.fixture(autouse=True)
def _notebook(monkeypatch, client):
    pin_clock(monkeypatch, NOW)
    client.post("/contacts", json={"name": "Priya Shah"})
    for title, when, who in (
        ("Harbour sync", "2026-12-10 14:00", ["Priya", "Tomas"]),
        ("Budget", "2026-12-17 09:00", ["Priya Shah"]),
        ("Harbour sync", "2026-12-28 14:00", ["Priya Shah", "Tomas"]),
        ("Boat plans", "2027-01-05", ["Lena"]),
    ):
        client.post("/meetings", json={"title": title, "when": when, "attendees": who})
    client.post("/entries/2/meeting/append", json={"section": "Decisions", "lines": ["- Hire the barge"]})
    client.post("/entries/2/meeting/append", json={"section": "Action items", "lines": ["- [ ] Send the quote", "- [x] Book a room"]})


@pytest.mark.parametrize("asked", ["when am I next meeting Priya Shah?", "When do I meet Priya next", "when is my next meeting with priya"])
def test_the_next_one_with_somebody(session, asked):
    assert parity_reads.answer(session, asked) == (
        "Your next meeting with Priya Shah is [Harbour sync](#/notes/3), Monday 28 December at 14:00, with Tomas."
    )


@pytest.mark.parametrize("asked", ["when did I last meet Priya", "when was my last meeting with Priya Shah?", "what was my last meeting with Priya"])
def test_the_last_one_says_what_it_decided_and_left_open(session, asked):
    assert parity_reads.answer(session, asked) == (
        "Your last meeting with Priya Shah was [Budget](#/notes/2), Thursday 17 December at 09:00.\n\n"
        "- Decided: Hire the barge\n- Still open: Send the quote"
    )


def test_the_next_one_of_all_and_a_day_with_no_time(session):
    assert parity_reads.answer(session, "what's my next meeting").startswith("Your next meeting is [Harbour sync](#/notes/3), Monday 28 December at 14:00")
    assert parity_reads.answer(session, "when do I next meet Lena") == "Your next meeting with Lena is [Boat plans](#/notes/4), Tuesday 5 January 2027."


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("who was in the budget meeting?", "Priya Shah was in [Budget](#/notes/2), Thursday 17 December at 09:00."),
        ("who is coming to the harbour sync", "Priya Shah and Tomas are down for [Harbour sync](#/notes/3), Monday 28 December at 14:00."),
        ("who was at the harbour sync", "Priya and Tomas were in [Harbour sync](#/notes/1), Thursday 10 December at 14:00."),
    ],
)
def test_who_was_there(session, asked, said):
    assert parity_reads.answer(session, asked) == said


@pytest.mark.parametrize("asked", ["what did we decide in the budget meeting?", "what was decided at my last meeting with Priya", "what did we agree in budget"])
def test_what_one_decided(session, asked):
    assert parity_reads.answer(session, asked) == "In [Budget](#/notes/2), Thursday 17 December at 09:00:\n\n- Decided: Hire the barge"


@pytest.mark.parametrize("asked", ["what's still open from the budget meeting", "what are the action items from my last meeting", "what was left open in the budget meeting?"])
def test_what_one_left_open(session, asked):
    assert parity_reads.answer(session, asked) == "In [Budget](#/notes/2), Thursday 17 December at 09:00:\n\n- Still open: Send the quote"


def test_nothing_decided_is_said_and_a_topic_is_left_to_the_notes(session):
    assert parity_reads.answer(session, "what did we decide in the harbour sync") == (
        "No decision is written in [Harbour sync](#/notes/1), Thursday 10 December at 14:00."
    )
    assert meetings_ask.answer(session, "what did we decide in March") is None
    assert meetings_ask.answer(session, "what did we decide about the barge") is None


def test_none_to_come_says_when_the_last_one_was(client, session):
    client.delete("/entries/3")
    assert parity_reads.answer(session, "when am I next meeting Tomas") == (
        "No meeting note with Tomas is still to come. The last one was [Harbour sync](#/notes/1), Thursday 10 December at 14:00."
    )


def test_a_reminder_to_meet_sooner_is_said_first(client, session):
    client.post("/reminders", json={"text": "Meet Priya for lunch", "due_at": "2026-12-26T12:00:00Z"})
    said = parity_reads.answer(session, "when am I next meeting Priya")
    assert said.startswith("You have a reminder first: “Meet Priya for lunch”, Saturday 26 December at 12:00.\n\nYour next meeting with Priya Shah is [Harbour sync]")


def test_what_it_does_not_know_is_left_to_the_notes(client, session):
    for asked in ("when am I next meeting Oscar", "who was in the band", "who was in the pottery class", "when did I last meet a deadline", "when did I first meet Priya"):
        assert meetings_ask.answer(session, asked) is None, asked


def test_a_private_meeting_is_never_said(client, session):
    from tessellate.core.database import Entry

    session.get(Entry, 3).is_private = True
    session.commit()
    assert "Harbour sync](#/notes/3)" not in (meetings_ask.answer(session, "when is my next meeting with Priya") or "")


def _two_priyas(client):
    client.post("/contacts", json={"name": "Priya Patel"})
    client.post("/meetings", json={"title": "Stock take", "when": "2026-12-03 10:00", "attendees": ["Priya Patel"]})


def test_a_first_name_two_people_have_answers_for_each_when_last_met(client, session):
    _two_priyas(client)
    said = parity_reads.answer(session, "when did I last meet Priya")
    assert "- Priya Patel: [Stock take](#/notes/5), Thursday 3 December at 10:00." in said
    assert "- Priya Shah: [Budget](#/notes/2), Thursday 17 December at 09:00." in said
    #: A note that writes only "Priya" says neither.
    assert "- Priya, surname not written: [Harbour sync](#/notes/1), Thursday 10 December at 14:00." in said


def test_a_first_name_two_people_have_answers_for_each_when_next_to_meet(client, session):
    _two_priyas(client)
    said = parity_reads.answer(session, "when am I next meeting Priya")
    assert "- Priya Shah: [Harbour sync](#/notes/3), Monday 28 December at 14:00." in said
    assert "- Priya Patel: no meeting note is still to come. The last was [Stock take](#/notes/5), Thursday 3 December at 10:00." in said
