"""Composer audit 2026-12-12 row 13 (LEDGER L-chat-482): answers were note
dumps behind a lead-in. "how fast was my 5km" said "Your notes say 5 km in
27:40, 5:32 a km, in “Ran 5km in 27:40 along the…”: Ran 5km in 27:40 along the
river." (the value three times); "how did I sleep" said "Slept 5 hours, felt
awful all day." with no one doing it; a reversed decision read "Changed your
mind: you use Postgres". Each answer is read in its assertion. Fixed clock."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_subject
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def book(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return client


def test_a_pace_is_one_sentence_that_answers_the_slot(book):
    said = _chat(book, "how fast was my 5km")["text"]
    assert said.startswith("Your 5 km took 27:40, 5:32 a km, on 15 November."), said
    assert "Your notes say" not in said and "“Ran 5km" not in said, said


@pytest.mark.parametrize(("asked", "lead"), [
    ("how did I sleep", "You slept 5 hours and felt awful all day."),
    ("what is the reporting service using", "You changed your mind: you use Postgres, not MongoDB, for the reporting service."),
])
def test_a_shorthand_lead_is_said_with_its_subject(book, asked, lead):
    said = _chat(book, asked)["text"]
    assert said.startswith(lead), said


def test_only_a_doing_gets_a_subject():
    said = composer_subject.give_subject
    assert said("Slept 5 hours, felt awful all day") == "You slept 5 hours and felt awful all day"
    assert said("Rung mum") == "You rang mum"
    #: An order, a label, a thing set for a day, a description and the weather keep their words.
    for kept in ("Read 20 books", "Decided: Postgres", "Booked for 18 December", "Refined, non-corny pickup lines",
                 "Rained all day, baked bread", "Left knee hurts", "Knee hurt a bit"):
        assert said(kept) == kept, kept
