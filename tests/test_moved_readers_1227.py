"""The newest word wins, for every reader: a day taken back, a thing returned, a plan called off."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from tessellate.ai import moved_on, promises
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock
from tests.test_moved_on import _notes


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def ask(client, question: str) -> str:
    body = {"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}
    with client.stream("POST", "/chat/stream", json=body) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


VET = "Vet visit on 6 January at 10:00"
MOVED = "The vet visit moved to 13 January"


def _days(*said: str) -> list[tuple[int, int, int]]:
    held = _notes(*((10 - n, content) for n, content in enumerate(said)))
    return [(c.was.note.id, c.now.note.id, c.now.value.day) for c in moved_on.changes(held)]


@pytest.mark.parametrize(
    "back",
    [
        "Vet visit is back on 6 January after all",
        "The vet visit is back to 6 January after all.",
        "Vet visit on 6 January after all",
        "Vet visit moved back to 6 January",
        "The vet visit is back on the original date, 6 January",
        "Vet visit is on again for 6 January",
    ],
)
def test_a_day_taken_back_is_the_day(back):
    #: The first note stands as written; the second is the one now wrong.
    assert _days(VET, MOVED, back) == [(2, 3, 6)]


def test_a_call_off_taken_back_is_no_call_off():
    assert _days(VET, "The vet visit is cancelled", "Vet visit is back on 6 January after all") == []


@pytest.mark.parametrize(
    "other",
    [
        "Is the vet visit back on 6 January after all?",
        "The vet visit might be back on 6 January after all",
        "Sam's vet visit is back on 6 January after all",
        "Back to work on 6 January after all",
    ],
)
def test_what_takes_nothing_back(other):
    assert (1, 2, 13) in _days(VET, MOVED, other)


@pytest.mark.parametrize("question", ["When is the vet visit?", "Is there a day set for the vet visit?"])
def test_chat_answers_the_day_taken_back(client, question):
    for note in (VET, MOVED, "Vet visit is back on 6 January after all"):
        made = client.post("/entries", json={"content": note})
        assert made.status_code == 201
    said = ask(client, question)
    assert "6 January" in said and "**Wednesday 13 January" not in said and not said.startswith("13")


@pytest.mark.parametrize(
    "returned",
    [
        "Duncan dropped the drill back this morning",
        "Duncan dropped my drill back.",
        "Duncan brought the drill back today",
        "Duncan gave the drill back yesterday",
    ],
)
def test_a_lent_thing_dropped_back_is_not_owed(session, returned):
    for days, content in ((5, "Lent Duncan my drill"), (0, returned)):
        session.add(Entry(content=content, created_at=SUITE_NOW))
        session.commit()
    assert [p.what for p in promises.Ledger(session).of("open")] == []


@pytest.mark.parametrize(
    "other",
    [
        "Duncan dropped the ladder back this morning",
        "Priya dropped the drill back this morning",
        "Duncan will drop the drill back tomorrow",
    ],
)
def test_it_is_still_owed(session, other):
    for content in ("Lent Duncan my drill", other):
        session.add(Entry(content=content, created_at=SUITE_NOW))
        session.commit()
    assert any("drill" in p.what for p in promises.Ledger(session).of("open"))


@pytest.mark.parametrize("returned", ["Duncan dropped the drill back this morning", "Duncan brought my drill back"])
def test_a_thing_to_be_got_back_is_got(session, returned):
    for content in ("I need to get my drill back from Duncan", returned):
        session.add(Entry(content=content, created_at=SUITE_NOW))
        session.commit()
    assert [p.what for p in promises.Ledger(session).of("open")] == []


@pytest.mark.parametrize(
    ("older", "newer"),
    [
        ("Lunch with Rosalind on 30 December at 12:30", "Lunch with Rosalind on Wednesday is called off, she has the flu"),
        ("Paint the hallway blue", "Changed my mind: the hallway will be grey, not blue"),
        ("Hallway colour: blue", "The hallway colour is now grey"),
        ("The hallway is going to be painted blue.", "Hallway is going to be grey instead of blue."),
    ],
)
def test_a_call_off_and_a_new_colour_are_found(older, newer):
    held = _notes((3, older), (0, newer))
    assert [(c.was.note.id, c.now.note.id) for c in moved_on.changes(held)] == [(1, 2)]


@pytest.mark.parametrize(
    ("older", "newer"),
    [
        ("Lunch with Rosalind on 30 December at 12:30", "Lunch with Oona on Wednesday is called off"),
        ("Lunch with Rosalind on 30 December at 12:30", "Is lunch with Rosalind on Wednesday called off?"),
        ("Lunch with Rosalind on 30 December at 12:30", "Lunch with Rosalind on Friday is called off"),
        ("Lunch with Rosalind on 30 December at 12:30", "> Lunch with Rosalind on Wednesday is called off"),
        ("Paint the hallway blue", "The kitchen is now grey"),
        ("Paint the hallway blue", "The hallway carpet is now grey"),
        ("Paint the hallway blue", "The hallway might be grey, not blue"),
        ("Paint the hallway blue", "Should the hallway be grey instead of blue?"),
    ],
)
def test_near_misses_change_nothing(older, newer):
    assert moved_on.changes(_notes((3, older), (0, newer))) == []


def test_a_week_leaves_out_what_was_moved_or_called_off(client):
    for note in (
        "Dentist on 8 August at 14:30", "Dentist moved to 12 August", "Lunch with Rosalind on 3 August at 12:30",
        "Lunch with Rosalind on Monday is called off", "Rehearsal on 2 August", "Rehearsal moved to 4 August",
    ):
        made = client.post("/entries", json={"content": note})
        assert made.status_code == 201
    said = ask(client, "what am I doing this week?")
    assert "4 August" in said and "Lunch" not in said and "2 August" not in said
    assert "8 August" not in ask(client, "what's on next week?")


def test_the_latest_on_a_person_is_the_payment_not_the_debt(client):
    for note in ("I owe Priyanka $45 for dinner", "Paid Priyanka the $45 today"):
        made = client.post("/entries", json={"content": note})
        assert made.status_code == 201
    assert "You owe" not in ask(client, "what's the latest with Priyanka?")


def test_a_date_set_is_when_it_is_and_a_private_note_is_not_answered_with_another(client, session):
    for note in ("Summer party is on 14 August", "Lawyer meeting on 20 August"):
        lawyer = client.post("/entries", json={"content": note}).json()["id"]
    session.execute(text("UPDATE entries SET is_private = 1 WHERE id = :i"), {"i": lawyer})
    session.commit()
    assert "14 August" in ask(client, "Is there a date set for the summer party?")
    said = ask(client, "When is the lawyer meeting?")
    assert "August" not in said and "do not say" in said


def test_still_on_the_old_day_is_answered_with_the_new_one(client):
    for note in ("Dentist on 8 August at 14:30", "Dentist moved to 12 August"):
        made = client.post("/entries", json={"content": note})
        assert made.status_code == 201
    assert ask(client, "Is the dentist still on 8 August?").startswith("**Wednesday 12 August")
