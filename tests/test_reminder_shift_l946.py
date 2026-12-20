"""L-chat-946: a reminder is moved against its own time, and a span before an event counts from the event (fixed clock)."""

from __future__ import annotations

import json

import pytest

from tests import _ask_set
from tests._clock import pin_clock


@pytest.fixture
def go(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in [*_ask_set.NOTES, "# Exam\n\nThe viva is on 22 December at 9am."]:
        manager.create_entry(session, note)
    session.commit()
    client.post("/reminders", json={"text": "Rent reminder", "due_at": "2026-12-26T09:00:00"})
    client.post("/reminders", json={"text": "Cake reminder", "due_at": "2026-12-22T10:00:00"})

    def ask(question):
        text, events = "", []
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
            for line in response.iter_lines():
                if line.strip():
                    event = json.loads(line)
                    events.append(event)
                    text += event.get("delta", "") if event.get("type") == "answer" else ""
        return text, next((e for e in events if e.get("type") == "act"), {})

    return ask


def _due(act):
    return act["steps"][0]["arguments"]["due_at"]


def test_snooze_by_a_week_adds_to_the_due_time(go):
    _, act = go("snooze the rent reminder by a week")
    assert _due(act).startswith("2027-01-02T09:00")


def test_snooze_for_a_length_still_counts_from_now(go):
    _, act = go("snooze the rent reminder for 2 hours")
    assert _due(act).startswith("2026-12-19T11:00")


def test_move_to_a_day_keeps_the_time_of_day(go):
    _, act = go("move the cake reminder to monday")
    assert _due(act).startswith("2026-12-21T10:00")


def test_move_to_a_day_and_time_takes_the_time_said(go):
    _, act = go("move the cake reminder to monday at 3pm")
    assert _due(act).startswith("2026-12-21T15:00")


@pytest.mark.parametrize(("question", "day"), [("remind me about jess's party two days before", "14 January"), ("remind me about the dentist a week before", "1 January")])
def test_a_span_before_an_event_names_its_day(go, question, day):
    text, _ = go(question)
    assert "What time on" in text and day in text, text


def test_a_span_with_its_clock_counts_from_the_event(go):
    _, act = go("remind me about jess's party the day before at 8am")
    assert _due(act).startswith("2027-01-15T08:00")


def test_a_span_that_has_passed_says_so(go):
    text, _ = go("remind me about the viva a week before")
    assert "already passed" in text and "22 December" in text, text
