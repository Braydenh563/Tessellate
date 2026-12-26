"""Asks the general answerer met badly in the running app on 2026-12-26, one test for each cause (L-chat-3671)."""

from __future__ import annotations

import datetime

import pytest

from tessellate.ai import capability, composer_general, composer_long

TODAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, TODAY, "x")
    return made.text if made else ""


@pytest.mark.parametrize(("question", "holds"), [
    ("fix this: me and him goes to the shop yesterday and buyed bread", "He and I went to the shop yesterday and bought bread."),
    ("correct my grammar: She dont like when peoples is late", "She doesn't like when people are late."),
    ("fix this: we needed the seed and he goed home", "We needed the seed and he went home."),
    ("rewrite this so it sounds friendlier: Your payment is overdue. Pay immediately.", "Could you please pay"),
    ("write a message to my friend saying sorry i forgot their birthday", "I'm so sorry I forgot your birthday."),
    ("draft a text telling my flatmate to clean the kitchen nicely", "Could you please clean the kitchen"),
    ("write a text asking my neighbour not to park in my spot", "not parking in my spot"),
    ("what year did the titanic sink", "15 April 1912"),
    ("whats 15% tip on 64.50 split 3 ways", "24.73 each"),
    ("tip on $60 at 20%", "$72"),
    ("are you chatgpt", "No"),
    ("i have a job interview tomorrow what should i say", "1."),
    ("what is a good gift for a 12 year old", "3."),
    ("what should i get my mum for christmas", "for your mum"),
    ("tell me a joke and then the capital of italy", "Rome"),
])
def test_what_was_asked_is_what_is_answered(question, holds):
    assert holds in said(question), said(question)


def test_a_birthday_forgotten_is_not_a_happy_one():
    assert "Happy birthday" not in said("write a message to my friend saying sorry i forgot their birthday")


def test_baby_names_keep_to_the_letter():
    rows = [line.split(". ")[1] for line in said("give me 5 baby names starting with m").splitlines() if line[:1].isdigit()]
    assert len(rows) == 5 and all(name.startswith("M") for name in rows)


@pytest.mark.parametrize("question", ["explain gravity to a 10 year old", "explain gravity like im 5", "explain gravity to a child"])
def test_a_reading_level_is_not_part_of_the_subject(question):
    assert said(question).startswith(said("explain gravity simply")[:60])


def test_an_age_in_the_subject_stays_in_it():
    assert "12 year old" in said("what is a good gift for a 12 year old")


def test_examples_belong_to_the_thing_before():
    asked = "what is a verb and give me 3 examples"
    assert composer_long.asked_parts(asked) == [asked]
    assert "Press below" not in said(asked)


def test_pros_and_cons_are_of_one_subject():
    made = composer_general.answer("pros and cons of working from home", TODAY)
    assert len(composer_general.subject_words(made)) == 1


@pytest.mark.parametrize("question", ["help", "please help", "can you remind me about things"])
def test_bare_asks_are_about_what_it_can_do(question):
    assert capability.asks(question)


def test_help_with_a_thing_is_not_bare():
    assert not capability.bare_help("help me with my essay")
