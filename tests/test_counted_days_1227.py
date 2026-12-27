"""Days counted from a named day, and lengths said with "after" and "before" (L-chat-7409, L-chat-7410).

"2 days before christmas what is due" listed everything before Christmas, and "how many notes after 20 words"
counted every note: "before" and "after" were read as a bound on dates before the number beside them was read.
"""

from __future__ import annotations

import json
import re
from datetime import date

import pytest

from tessellate.ai import recognise as rec, vocative
from tests.test_vocatives import _stream

TODAY = date(2026, 12, 1)
D23, D24, D25 = date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 25)


@pytest.mark.parametrize("words, start, end", [
    ("2 days before christmas", D23, D23),
    ("two days before christmas day", D23, D23),
    ("the day before christmas", D24, D24),
    ("the day before christmas eve", D23, D23),
    ("a day after christmas eve", D25, D25),
    ("a week after new year's day", date(2027, 1, 8), date(2027, 1, 8)),
    ("3 days after halloween", date(2027, 11, 3), date(2027, 11, 3)),
])
def test_a_day_counted_from_a_named_day_is_that_day(words, start, end):
    assert rec.span(words, TODAY)[:2] == (start, end)


@pytest.mark.parametrize("question", [
    "due christmas eve", "what's due the day before christmas eve", "what is on new year's eve",
])
def test_the_eve_of_a_holiday_is_no_name_for_the_assistant(question):
    said = vocative.split(question)
    assert said.question == question and not said.names


@pytest.fixture
def notebook(client):
    for text in (
        "Buy cards due 23 December", "Car tax due 24 December", "Essay due 10 December",
        "Garden plan: " + "dig the bed and feed the soil then plant the beans in rows " * 3,
        "Bins out", "Post the parcel",
    ):
        made = client.post("/entries", json={"content": text})
        assert made.status_code == 201
    return client


@pytest.mark.parametrize("question", [
    "what is due 2 days before christmas", "2 days before christmas what is due", "what's due the day before christmas eve",
])
def test_what_is_due_on_a_counted_day_is_that_day_alone(notebook, question):
    text, _ = _stream(notebook, question)
    assert "Buy cards" in text and "23 December" in text, text
    assert "Car tax" not in text and "Essay" not in text, text


def test_before_christmas_is_still_everything_before_it(notebook):
    text, _ = _stream(notebook, "what is due before christmas")
    assert "Buy cards" in text and "Car tax" in text, text


def test_the_next_dated_item_names_its_year_once(notebook):
    text, _ = _stream(notebook, "what is due a week after new year's day")
    assert "nothing dated" in text and "next" in text.lower(), text
    assert not re.search(r"\b(20\d\d) \1\b", text), text


@pytest.mark.parametrize("more, less", [("after", "before"), ("over", "under"), ("beyond", "below")])
def test_notes_after_a_number_of_words_are_the_longer_ones(notebook, more, less):
    longer, _ = _stream(notebook, f"how many notes {more} 20 words")
    shorter, _ = _stream(notebook, f"how many notes {less} 3 words")
    assert "1 note " in longer and "20 words" in longer and "Garden plan" in longer, longer
    assert "1 note " in shorter and "Bins out" in shorter, shorter


def test_an_answer_about_what_changed_names_its_notes_as_sources(client):
    """"What is my rent" after it went up answered with both notes in its words and no source under them."""
    old, new = (client.post("/entries", json={"content": text}).json()["id"]
                for text in ("# Flat\n\nRent is £800 a month.", "Rent went up to £950 a month."))
    events = [json.loads(line) for line in client.post("/chat/stream", json={"question": "what is my rent"}).text.splitlines() if line.strip()]
    rows = [r for e in events if e["type"] == "grounding" for r in e["sentences"]]
    assert {r["note_id"] for r in rows} == {old, new}, events
