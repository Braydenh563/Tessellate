"""L-chat-1103 part 1: a cold "the other one?" (no answer before it, nothing open or attached) asks which one.

With history it still follows the answer before (`tests/test_composer_r9_follow_1109.py`)."""

from __future__ import annotations

import pytest

import tests._seed_r9_1109 as sd
from tessellate.ai import composer_this

PHRASES = ("the other one?", "the other one", "and the other one?", "what about the other one", "how about the other one?", "the other one please", "the other note", "the other one then?")


@pytest.mark.parametrize("phrase", PHRASES)
@pytest.mark.parametrize("notes_only", [True, False], ids=["ask", "chat"])
def test_a_cold_the_other_one_asks_which_one(client, session, monkeypatch, phrase, notes_only):
    sd.seed(session)
    sd.fix_clock(monkeypatch)
    text = sd.ask(client, phrase, notes_only=notes_only)["text"]
    assert text.startswith("Which one do you mean?"), (phrase, text)


def test_other_phrasings_that_are_not_the_bare_ask_are_left_alone():
    assert not composer_this.asks_the_other("the other one is in the kitchen note")
    assert not composer_this.asks_the_other("what is the other one called in my notes about sourdough")
    assert composer_this.asks_the_other("And the other one?")
