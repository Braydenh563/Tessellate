"""A question put in other words finds the card written for it, and only that one (L-chat-8402, `ai/composer_words_alike.py`)."""

from __future__ import annotations

import datetime

import pytest

from tessellate.ai import composer_general, composer_known, composer_words_alike as likeness

TODAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, TODAY)
    return made.text if made and made.kind != "near" else ""


@pytest.mark.parametrize(
    ("question", "holds"),
    [
        ("how many bones in an adult human", "206"),
        ("what year did the first iphone come out", "2007"),
        ("why does 0.1 + 0.2 not equal 0.3 in my code", "binary"),
        ("what language do they mostly speak in brazil", "Portuguese"),
        ("theres a mouse in my flat help", "trap"),
        ("best way to get red wine out of a white tablecloth", "cold water"),
        ("walk me through how a bill becomes a law", "parliament"),
    ],
)
def test_a_question_in_other_words_finds_its_card(question, holds):
    assert holds.lower() in said(question).lower(), said(question)


@pytest.mark.parametrize(
    ("question", "never"),
    [
        ("what is the coldest temperature ever recorded", "hottest temperature ever recorded"),  # opposites are used alike
        ("how many feet in 2.5 miles", "A mile is 5,280 feet"),  # a figure the card lacks is a sum
        ("what's the longest river in south america", "Mississippi"),  # nor is one place another
        ("difference between weather and climate", "climate change is"),  # half a pair is not the pair
    ],
)
def test_words_that_are_only_used_alike_are_told_apart(question, never):
    found = composer_known.clearly(question)
    assert found is None or never.lower() not in f"{found[0]['ask'][0]} {found[0]['answer']}".lower()


@pytest.mark.parametrize("remark", ["thanks a lot", "good night", "i love you", "how are you"])
def test_what_is_said_and_not_asked_gets_no_card(remark):
    assert composer_general.answer(remark, TODAY) is None


def test_with_no_table_nothing_is_alike(monkeypatch):
    import numpy as np

    monkeypatch.setattr(likeness, "_table", lambda: ({}, np.zeros((0, 64), np.int8)))
    assert likeness.Askings(["how to boil an egg"], [0]).rank("how to boil an egg") == []


@pytest.mark.parametrize(
    ("told", "holds"),
    [
        ("my gran is in hospital and im scared", "doctors"),
        ("ive been made redundant today", "in writing"),
        ("i had a massive row with my mum and feel awful", "row|close"),
        ("nobody remembered my birthday", "hurts"),
        ("we're expecting a baby in the summer, only just found out", "Congratulations"),
        ("I finally finished paying off my credit card", "Well done|Congratulations"),
        ("ugh my boss took credit for my work again", "unfair"),
    ],
)
def test_news_and_feelings_are_met_as_what_they_are(told, holds):
    import re

    made = composer_general.answer(told, TODAY)
    assert made and made.kind == "feeling" and re.search(holds, made.text), made


def test_a_question_about_the_notes_is_not_taken_for_a_feeling():
    made = composer_general.answer("did i have a row with my mum in march", TODAY)
    assert made is None or made.kind != "feeling"
