"""L-chat-861: the three misses of the 2026-10-12 composer probe stay answered (no model).

The probe: "oldest note" answered "Nothing comes up for oldest"; "what did i write
yesterday" on an empty day answered the generic not-found line; "when is my dentist
appointment" answered from the booking note and then added that no note mentions
"appointment". Each is pinned here through the chat route.
"""

from __future__ import annotations

import json
import re
from datetime import datetime

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 20, 12, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture()
def notebook(session):
    for text, day in (
        ("# Dentist\n\nBooked for Tuesday 22 December at 3pm with Dr Lee.", datetime(2026, 12, 14, 9)),
        ("# Haircut\n\nVisit on Friday at 10am.", datetime(2026, 12, 17, 9)),
    ):
        entry = manager.create_entry(session, text)
        entry.created_at = entry.updated_at = day
    session.commit()
    return session


def _ask(client, question: str) -> str:
    text = []
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        for line in response.iter_lines():
            if line.strip() and (event := json.loads(line)).get("type") == "answer":
                text.append(event["delta"])
    return "".join(text)


def test_oldest_note_names_the_first_note(client, notebook):
    said = _ask(client, "oldest note")
    assert "Dentist" in said and "Haircut" not in said and "Nothing comes up" not in said


def test_an_empty_yesterday_says_so_and_names_the_last_day_written(client, notebook):
    said = _ask(client, "what did i write yesterday")
    assert said.startswith("You wrote nothing yesterday"), said
    assert "17 December" in said and "couldn't find" not in said


@pytest.mark.parametrize("word", ["appointment", "booking", "visit", "check-up"])
def test_an_appointment_by_any_of_its_names_is_the_booking_with_no_unmatched_line(client, notebook, word):
    said = _ask(client, f"when is my dentist {word}")
    assert "22 December" in said, said
    assert "mention" not in said and "can't find" not in said and "couldn't find" not in said, said


def test_a_visit_note_answers_the_appointment_question(client, notebook):
    said = _ask(client, "when is my haircut appointment")
    #: Owner, 2026-12-21: a weekday said alone reads with its date ("Friday 18 December at 10am"), so the date may sit between.
    assert re.search(r"Friday (?:18 December )?at 10am", said) and "mention" not in said and "days ago" not in said, said
