""""Prepare me for my next meeting", in Ask and Chat, with no model: what the sheet's Before you meet shows, in words."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.api import meeting_brief
from tests._clock import pin_clock

NOW = datetime(2026, 12, 24, 10, 30)


@pytest.fixture(autouse=True)
def _notebook(monkeypatch, client):
    pin_clock(monkeypatch, NOW)
    client.post("/contacts", json={"name": "Priya Shah", "birthday": "1990-12-30"})
    for title, when in (("Harbour sync", "2026-12-10 14:00"), ("Harbour sync", "2026-12-28 14:00"), ("Solo review", "2026-12-29 09:00")):
        client.post("/meetings", json={"title": title, "when": when, "attendees": [] if title == "Solo review" else ["Priya", "Tomas"]})
    client.post("/entries/1/meeting/append", json={"section": "Decisions", "lines": ["- Hire the barge"]})
    client.post("/entries/1/meeting/append", json={"section": "Action items", "lines": ["- [ ] Send the quote"]})
    client.post("/entries", json={"content": "I told Priya Shah I'd send the tide tables."})


BRIEF = (
    "[Harbour sync](#/notes/2) is Monday 28 December at 14:00, with Priya and Tomas.\n\n"
    "**Last time**, [Harbour sync](#/notes/1), Thursday 10 December at 14:00\n"
    "- Decided: Hire the barge\n- Still open: Send the quote\n\n"
    "**Priya Shah**\n- You said you would: [Send the tide tables](#/notes/4)\n- Birthday Wednesday 30 December, turning 36"
)


@pytest.mark.parametrize(
    "asked",
    [
        "prepare me for my next meeting",
        "Brief me for the harbour sync",
        "what do I need to know before the harbour sync?",
        "get me ready for my meeting with Priya",
        "what should I know before my next meeting with Priya Shah",
        "help me prepare for the harbour sync meeting",
    ],
)
def test_what_to_know_before_it(session, asked):
    assert meeting_brief.answer(session, asked) == BRIEF


def test_one_with_nothing_behind_it_says_so(session):
    assert meeting_brief.answer(session, "prepare me for the solo review") == (
        "[Solo review](#/notes/3) is Tuesday 29 December at 09:00.\n\nYour notes hold nothing else for it: no earlier meeting, and nothing open with anybody coming."
    )


@pytest.mark.parametrize("asked", ["prepare me for the exam", "brief me on the boat", "what do I need to know before winter", "prepare a meeting with Priya"])
def test_what_is_no_meeting_is_left_to_the_notes(session, asked):
    assert meeting_brief.answer(session, asked) is None


def test_the_chat_says_it(client):
    said = client.post("/chat", json={"question": "prepare me for my next meeting"}).json()["ai_response"]
    assert "**Last time**" in said and "Send the quote" in said
