"""Under a general answer the buttons ask on about the same thing (L-chat-8402)."""

from __future__ import annotations

import datetime
import json

import pytest

from tessellate.ai import composer_calc, composer_general
from tessellate.ai.composer_study_base import Ctx
from tests._clock import pin_clock

TODAY = datetime.date(2026, 12, 26)


def _asks(question: str) -> list[str]:
    general = composer_general.answer(question, TODAY)
    assert general is not None, question
    return composer_general.next_asks(general, question)


@pytest.mark.parametrize(("question", "word"), [
    ("can dogs eat grapes", "dogs"), ("how do i fix a dripping tap", "dripping"), ("how do i ask my boss for a raise", "ask"),
    ("how do i get red wine out of carpet", "carpet"), ("why is the sky blue", "blue"),
])
def test_the_next_questions_are_on_the_same_thing(question, word):
    asks = _asks(question)
    assert any(word in a.lower() for a in asks), asks
    assert len(asks) <= 3 and question not in [a.lower() for a in asks]
    assert all(composer_general.answer(a, TODAY) is not None for a in asks), asks


@pytest.mark.parametrize("question", ["what's 18% of 2640", "write a limerick about a cat"])
def test_what_no_card_is_near_offers_none_of_them(question):
    general = composer_general.answer(question, TODAY)
    assert general is None or composer_general.next_asks(general, question) == general.asks


def test_the_app_shows_them(client):
    with client.stream("POST", "/chat/stream", json={"question": "can dogs eat grapes", "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    chips = [a for e in events if e["type"] == "offer" for a in e["offer"].get("asks", [])]
    assert any("dogs" in c for c in chips) and "Notebook statistics" not in chips, chips


def _said(client, question: str) -> str:
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as response:
        return "".join(e.get("delta", "") for e in map(json.loads, filter(str.strip, response.iter_lines())) if e["type"] == "answer")


@pytest.mark.parametrize(("question", "used"), [
    ("can dogs eat grapes", "neither"), ("how do i fix a dripping tap", "neither"), ("what does rex like", "notes"),
])
def test_the_badge_says_where_the_answer_came_from(client, question, used):
    client.post("/entries", json={"content": "Rex\n\nRex the dog likes the park."})
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    assert [e["used"] for e in events if e["type"] == "source"] == [used]
    assert not any("from" in e or "read_by" in e for e in events)


def test_a_weekday_in_a_note_of_today_has_its_date_when_the_day_is_asked(client, monkeypatch):
    """L-chat-8402: "when am I ringing mum" said "on Friday at 5pm ... written today" and no date."""
    pin_clock(monkeypatch, datetime.datetime(2026, 12, 27, 12))
    client.post("/entries", json={"content": "# Call\n\nRinging mum on Friday at 5pm."})
    said = _said(client, "when am I ringing mum")
    assert "on Friday 1 January 2027 at 5pm" in said and "in 5 days" in said, said
    listed = _said(client, "what did I write about mum")
    assert "on Friday at 5pm" in listed, listed  # a note of today is told in its own words


def test_a_thing_the_notes_do_not_say_names_no_weather_app(client):
    client.post("/entries", json={"content": "# Allotment committee\n\nChair is Noor. Next meeting Thursday."})
    said = _said(client, "who is the treasurer")
    assert said.startswith("Your notes do not say who the treasurer is.") and "weather" not in said, said


@pytest.mark.parametrize("asked", ["what day of the week will 1 january 2027 be", "what day will 1 january 2027 fall on"])
def test_the_day_of_a_date_is_asked_with_its_verb_last(asked):
    said = composer_calc.answer(Ctx(question=asked, notes=[], now=datetime.datetime(2026, 12, 27, 12))).text
    assert "Friday" in said and "2027 be" not in said and "fall" not in said, said
