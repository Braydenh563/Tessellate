"""Asks that read badly on a seeded notebook (2026-12-27): a holiday asked for its day said "which note might it be in",
"recap my career notes" took the verb for part of the subject, a note with only a title left "**Tax things**: " in a list,
and two questions about captions and table numbers never reached their Guide topic."""

from __future__ import annotations

import pytest

from tests import _composer_book as nb
from tests._clock import pin_clock
from tests.test_composer_overview_1743 import ask


@pytest.fixture
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


@pytest.mark.parametrize("question, day", [("when is Christmas", "25 December 2026"), ("what day is Easter this year", "28 March 2027")])
def test_a_holiday_is_answered_with_its_day(client, book, question, day):
    assert day in ask(client, question)["text"]


def test_recap_is_the_asking_not_the_subject(client, book):
    text = ask(client, "recap my career notes")["text"]
    assert "recap" not in text, text


def test_a_title_only_note_has_no_dangling_colon(client, book):
    text = ask(client, "recap my career notes")["text"]
    assert not any(line.rstrip().endswith(":") and line.startswith("- ") for line in text.splitlines()), text
    assert "**Tax things**: \n" not in text + "\n", text


@pytest.mark.parametrize("question", ["how do I add a caption", "how do I number the figures", "how do table numbers work"])
def test_captions_and_table_numbers_reach_their_guide_topic(client, book, question):
    assert "numbers its figures" in ask(client, question)["text"]
