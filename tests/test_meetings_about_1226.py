"""What a meeting came to, and who was met in a stretch of days, asked for in Ask and Chat, with no model.

A summary had read "Here are your 3 matching notes: - [ ]." """

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import parity_reads
from tests._clock import pin_clock

NOW = datetime(2026, 12, 24, 10, 30)


@pytest.fixture(autouse=True)
def _notebook(monkeypatch, client):
    pin_clock(monkeypatch, NOW)
    client.post("/contacts", json={"name": "Priya Shah"})
    for title, when, who in (
        ("Harbour sync", "2026-11-26 14:00", ["Lena"]),
        ("Harbour sync", "2026-12-10 14:00", ["Priya", "Tomas"]),
        ("Budget", "2026-12-17 09:00", ["Priya Shah"]),
        ("Harbour sync", "2026-12-28 14:00", ["Priya Shah", "Tomas"]),
    ):
        client.post("/meetings", json={"title": title, "when": when, "attendees": who})
    for section, lines in (
        ("Agenda", ["1. Venue"]),
        ("Notes", ["The boathouse is free in May.", "- Budget is tight"]),
        ("Decisions", ["- Hire the barge"]),
        ("Action items", ["- [ ] Send the quote", "- [x] Book a room"]),
    ):
        client.post("/entries/2/meeting/append", json={"section": section, "lines": lines})


@pytest.mark.parametrize(
    "asked",
    ["summarise the harbour sync", "Tell me about the harbour sync", "what happened in the harbour sync meeting?", "how did the harbour sync go", "recap my harbour sync"],
)
def test_a_meeting_is_told_by_what_it_came_to(session, asked):
    assert parity_reads.answer(session, asked) == (
        "[Harbour sync](#/notes/2), Thursday 10 December at 14:00, with Priya and Tomas.\n\n"
        "- The boathouse is free in May.\n- Budget is tight\n- Decided: Hire the barge\n- Still open: Send the quote\n- Done: Book a room\n\n"
        "There is one earlier meeting of that name. The next is Monday 28 December at 14:00."
    )


def test_a_meeting_with_nothing_written_says_so(session):
    assert parity_reads.answer(session, "summarise the budget meeting") == (
        "[Budget](#/notes/3), Thursday 17 December at 09:00, with Priya Shah.\n\nNothing is written in it yet."
    )


@pytest.mark.parametrize("asked", ["summarise the harbour", "tell me about Priya", "summarise my notes", "tell me about the venue"])
def test_what_names_no_meeting_is_left_to_the_notes(session, asked):
    assert parity_reads.answer(session, asked) is None


@pytest.mark.parametrize("asked", ["who have I met this month", "who did I meet this month?", "Who have I met with this month"])
def test_who_was_met_each_with_the_last_time(session, asked):
    assert parity_reads.answer(session, asked) == (
        "You met two people in two meetings this month:\n\n"
        "- [Priya Shah](#/library/contacts/1): [Budget](#/notes/3), Thursday 17 December at 09:00, and one more\n"
        "- Tomas: [Harbour sync](#/notes/2), Thursday 10 December at 14:00"
    )


def test_a_stretch_with_no_meeting_says_so(session):
    assert parity_reads.answer(session, "who did I meet yesterday") == "No meeting note is dated yesterday."
    assert parity_reads.answer(session, "who have I met about the boat") is None


@pytest.mark.parametrize("asked", ["summarise the budget", "how did the budget go", "recap the budget"])
def test_an_empty_meeting_does_not_take_the_question_from_other_notes(client, session, asked):
    client.post("/entries", json={"content": "# Budget\n\nRent is 900 a month and the float is 250."})
    assert parity_reads.answer(session, asked) is None


def test_an_untouched_agenda_is_nothing_written(client, session):
    client.post("/meetings", json={"title": "Stock take", "when": "2026-12-29 10:00", "attendees": ["Lena"]})
    said = parity_reads.answer(session, "summarise the stock take meeting")
    assert "still to come" in said and "Agenda" not in said and "1." not in said
