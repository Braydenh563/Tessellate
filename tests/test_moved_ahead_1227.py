"""A change whose start is still ahead keeps the present figure and says the coming one with when it starts
(L-chat-11700, L-chat-11701). Notes "Gym is £30 a month" on 5 January, then a later line written 20 December."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core.database import Entry
from tests._clock import pin_clock

NOW = datetime(2026, 12, 27, 9)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def ask(client, question: str) -> str:
    body = {"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}
    with client.stream("POST", "/chat/stream", json=body) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


def _write(client, session, later: str, written: datetime = datetime(2026, 12, 20, 9)) -> None:
    for content, at in (("Gym is £30 a month", datetime(2026, 1, 5, 9)), (later, written)):
        made = client.post("/entries", json={"content": content})
        assert made.status_code == 201
        session.get(Entry, made.json()["id"]).created_at = at
    session.commit()


AHEAD = [
    ("Gym is being raised to £34 a month from March", "March"),
    ("Gym has been raised to £34 a month from January", "January"),
    ("Gym will be raised to £34 a month from March", "March"),
    ("Gym goes up to £34 a month on 1 January", "January"),
    ("Gym goes up to £34 a month on January 1st", "January"),
    ("Gym goes up to £34 a month next month", "January"),
    ("Gym is going up to £34 a month next month", "January"),
    ("Gym is due to rise to £34 a month in March", "March"),
    ("Gym is set to rise to £34 a month from March", "March"),
    ("Gym is about to become £34 a month", ""),
    ("Gym is due to rise to £34 a month", ""),
    ("Gym becomes £34 a month in May", "May"),
    ("Gym will cost £34 a month from next year", "January"),
    ("From March the gym is £34 a month", "March"),
]


@pytest.mark.parametrize("later, when", AHEAD)
@pytest.mark.parametrize("question", ["How much is the gym?", "What does the gym cost?"])
def test_a_change_still_ahead_keeps_the_present_figure(client, session, later, when, question):
    _write(client, session, later)
    said = ask(client, question)
    assert "£30" in said and "£34" in said and "in all" not in said, said
    assert said.index("£30") < said.index("£34"), said
    assert when in said.split("£34")[0], said


@pytest.mark.parametrize("later, when", AHEAD)
def test_what_it_will_cost_says_one_amount_for_each_time(client, session, later, when):
    _write(client, session, later)
    said = ask(client, "What will the gym cost?")
    assert "£64" not in said and "in all" not in said, said
    assert "£30" in said and "£34" in said and when in said, said


HELD = [
    ("Gym has been raised to £34 a month", datetime(2026, 12, 20, 9)),
    ("Gym is now £34 a month", datetime(2026, 12, 20, 9)),
    ("Gym went up to £34 a month in January", datetime(2026, 12, 20, 9)),
    ("Gym has been raised to £34 a month from January", datetime(2026, 3, 1, 9)),
    ("Gym goes up to £34 a month on 1 December", datetime(2026, 11, 1, 9)),
    ("Gym goes up to £34 a month next month", datetime(2026, 11, 1, 9)),
]


@pytest.mark.parametrize("later, written", HELD)
def test_a_change_that_has_started_is_the_answer(client, session, later, written):
    _write(client, session, later, written)
    said = ask(client, "How much is the gym?")
    assert said.lstrip("*").startswith("£34"), said


@pytest.mark.parametrize("question", ["What will the gym cost?", "What does the gym cost?", "What is the gym going to cost me?", "What will I pay for the gym?"])
def test_a_cost_is_one_amount_once_changed(client, session, question):
    _write(client, session, "Gym is now £34 a month")
    said = ask(client, question)
    assert said.lstrip("*").startswith("£34") and "£64" not in said and "in all" not in said, said


@pytest.mark.parametrize("question", ["What do I pay a month?", "What do I pay for the gym?", "What are my subscriptions?"])
@pytest.mark.parametrize("later, now, then", [
    ("Gym is now £34 a month", "£34", ""),
    ("Gym goes up to £34 a month on 1 January", "£30", "From 1 January 2027 it is £34"),
])
def test_a_list_of_amounts_holds_one_for_each_thing(client, session, question, later, now, then):
    _write(client, session, later)
    said = ask(client, question)
    assert "in all" not in said and now in said and then in said, said
    #: One thing may tell what it was, after what it is; it is never added to it.
    assert "£64" not in said and (then or "£30" not in said or said.index("£34") < said.index("£30")), said
