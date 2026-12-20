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

