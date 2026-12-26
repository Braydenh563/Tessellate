"""A length bound is read however it is worded (L-chat-7409): "how many notes after 20 words" counted every note."""

from __future__ import annotations

import pytest

from tests import _composer_book as nb
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

#: Each wording beside the one the reader already knew.
SAME = {
    "over 20 words": ["after 20 words", "past 20 words", "beyond 20 words", "exceeding 20 words", "that exceed 20 words", "with in excess of 20 words"],
    "at least 20 words": ["from 20 words up", "of 20 words or more", "with 20 words plus", "of 20 words and up", "from 20 words", "with 20 words or above",
                          "that are 20 words or more"],
    "under 20 words": ["before 20 words", "below 20 words"],
    "at most 10 words": ["within 10 words", "of 10 words or fewer", "with 10 words max", "of 10 words and under"],
}


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


def _count(client, asked: str) -> str:
    said = _ask(client, f"how many notes {asked}", notes_only=True, answer_from="notes")["text"]
    return said.split("\n", 1)[0].split(" note", 1)[0]


@pytest.mark.parametrize("known,asked", [(known, asked) for known, others in SAME.items() for asked in others])
def test_a_wording_of_a_length_bound_counts_what_the_known_one_does(client, book, known, asked):
    assert _count(client, known) != f"You have {len(nb.NOTES)}"
    assert _count(client, asked) == _count(client, known)


@pytest.mark.parametrize("asked", ["how many notes after 20 may", "how many notes from 20 september", "how many notes before 20 september"])
def test_a_date_after_those_words_is_still_a_date(client, book, asked):
    assert "words" not in _ask(client, asked, notes_only=True, answer_from="notes")["text"].split("\n", 1)[0]
