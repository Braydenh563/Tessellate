"""The answer readers (L-chat-741 to 755, 760, 761): each row names a class, and its test asks the class in eight or more
phrasings on one seeded notebook (`_seed_reads_chatcd.py`), not the one sentence the audit quoted."""

from __future__ import annotations

import pytest

from tests._clock import SUITE_NOW, pin_clock
from tests._seed_reads_chatcd import seed
from tests.test_composer_route_688 import _ask


@pytest.fixture()
def book(client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    seed(session)
    return lambda q, **kw: _ask(client, q, use_tools=False, **kw)["text"]


# --- L-chat-747: a typo is read as the notebook's word before it is split into two ---------------------

TYPOS = [
    "wen is the acounting exam",
    "when is the acounting exam",
    "whens the acounting exam",
    "when is my acounting exam",
    "acounting exam date",
    "what time is the acounting exam",
    "tell me about the acounting exam",
    "when's the acounting exam?",
    "is there an acounting exam",
]


@pytest.mark.parametrize("question", TYPOS)
def test_a_typo_is_the_notebooks_word_not_two_words(book, question):
    text = book(question)
    assert "a counting" not in text
    assert "Accounting exam on 12 January" in text
    assert "Marketing Principles" not in text.split("Also")[0]


# --- L-chat-746: a world fact is said to be one; a yes/no ask on a named day searches the day's name ---

WORLD = [
    "who won the world cup in 2022",
    "who won the 2022 world cup",
    "who invented the telephone",
    "what year did the titanic sink",
    "how many people live in japan",
    "who is the ceo of apple",
    "when did world war 2 end",
    "how tall is mount everest",
]


@pytest.mark.parametrize("question", WORLD)
def test_a_world_fact_gets_the_general_knowledge_line_not_a_search_miss(book, question):
    text = book(question)
    assert "general knowledge" in text
    assert "other item" not in text and "couldn't find" not in text


NAMED_DAY = [
    "am I working on christmas day?",
    "do i have to work christmas day",
    "do I work on christmas day",
    "is christmas day a day off",
    "do I have christmas day off",
    "am I off on christmas day",
    "am I rostered on christmas day",
    "will I be working on christmas day?",
]


@pytest.mark.parametrize("question", NAMED_DAY)
def test_a_yes_no_ask_on_a_named_day_finds_the_note_that_says_it(book, question):
    assert "Christmas Day off" in book(question)


# --- L-chat-755: a count of what was written today is the rows listed, typed as what they are ----------

WROTE_TODAY = [
    "what did I write today?",
    "what did I write today",
    "show me what I wrote today",
    "what have I written today",
    "what notes did I write today",
    "anything I wrote today",
    "what did I save today",
    "notes from today",
]


@pytest.mark.parametrize("question", WROTE_TODAY)
def test_the_count_of_today_is_the_rows_listed_and_a_board_is_no_note(book, session, question):
    from tests._seed_reads_chatcd import seed_today

    seed_today(session)
    text = book(question)
    rows = [line for line in text.splitlines() if line.startswith("- ")]
    assert "two notes and made three documents" in text
    assert len(rows) == 5
    assert "Semester plan" not in text
