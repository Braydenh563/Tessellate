"""A new figure is still to come only when its own words say so; told in the past tense, it holds. Read through
POST /chat/stream, the day fixed at 27 December."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core.database import Entry
from tests._clock import pin_clock

#: (first note, later note, the day each was written, the question, the figure that holds, the one that does not)
HELD = [
    ("Netflix subscription is £10 a month", "Netflix subscription went up to £13 a month in November", (1, 5), (12, 20), "how much is Netflix", "£13", "£10"),
    ("Phone bill is £28 a month", "Phone bill increased to £35 a month in May", (1, 5), (6, 15), "what is my phone bill", "£35", "£28"),
    ("Window cleaner charges £12", "Window cleaner now charges £15, he told me in June", (1, 5), (6, 15), "how much does the window cleaner charge", "£15", "£12"),
    ("Parking permit costs £80", "Parking permit now costs £95 as of 1 March, chat in January", (1, 5), (3, 2), "how much is the parking permit", "£95", "£80"),
    ("Rent is $1,800 a month.", "Rent went up to $1,950 in January", (1, 5), (2, 3), "what is my rent", "$1,950", "$1,800"),
    ("Internet is £22 a month", "Internet became £27 a month as of September", (1, 5), (12, 20), "how much is internet", "£27", "£22"),
    ("Gym is £30 a month", "Gym went from £30 to £34 a month, starting in March", (1, 5), (4, 1), "how much is the gym", "£34", "£30"),
    ("Water bill is £20 a month", "Water bill is £24 a month now, I will ring them in January", (1, 5), (12, 20), "how much is the water bill", "£24", "£20"),
]
#: (first note, later note, question, the figure that holds, the one to come)
TO_COME = [
    ("Storage unit is £60 a month", "Storage unit is due to go to £72 a month in January", "how much is the storage unit", "£60", "£72"),
    ("Rent is $1,800 a month.", "Rent goes up to $1,950 in January.", "what is my rent", "$1,800", "$1,950"),
    ("Broadband is £25 a month", "Broadband will be £31 a month from February", "how much is broadband", "£25", "£31"),
    ("Netflix is £10 a month", "Netflix is going to be £13 a month in January", "how much is Netflix", "£10", "£13"),
    ("Parking permit costs £80", "From January, parking permit costs £95", "how much is the parking permit", "£80", "£95"),
    ("Gym is £30 a month", "Gym is £34 a month, starting on 1st March", "how much is the gym", "£30", "£34"),
    ("Phone bill is £28 a month", "Phone bill is going up to £35 a month from next April", "what is my phone bill", "£28", "£35"),
]


def _said(client, session, monkeypatch, notes, question) -> str:
    pin_clock(monkeypatch, datetime(2026, 12, 27, 12))
    for body, (month, day) in notes:
        row = session.get(Entry, client.post("/entries", json={"content": body}).json()["id"])
        row.created_at = datetime(2026, month, day, 12)
    session.commit()
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.mark.parametrize("first,later,wrote_first,wrote_later,question,holds,old", HELD)
def test_a_rise_told_as_past_holds(client, session, monkeypatch, first, later, wrote_first, wrote_later, question, holds, old):
    said = _said(client, session, monkeypatch, [(first, wrote_first), (later, wrote_later)], question)
    assert said.startswith(f"**{holds}") and "it is **" not in said, said


@pytest.mark.parametrize("first,later,question,holds,ahead", TO_COME)
def test_a_rise_told_as_to_come_waits(client, session, monkeypatch, first, later, question, holds, ahead):
    said = _said(client, session, monkeypatch, [(first, (10, 1)), (later, (12, 20))], question)
    assert said.startswith(f"**{holds}") and f"it is **{ahead}" in said, said
