"""L-chat-348: a negative table beside the positive one, and #tags route to tag acts first."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands

NOW = datetime(2026, 12, 6, 9, 0)

#: sentence -> the act it is.
POSITIVE = {
    "write down in the budget note that rent went up": "append",
    "jot down in the budget note: rent went up": "append",
    "remove #books from the dune note": "untag",
    "delete #books from the dune note": "untag",
    "take #books off the dune note": "untag",
    "add #books to the dune note": "tag",
    "tag the dune note #books": "tag",
    "remove the dune note": "delete",
    "note to self: buy milk": "new_note",
    "write down that I like tea": "new_note",
}
#: sentences that look like an act and are not one. A ratchet: it only grows.
NEGATIVE = [
    "note to self is a good film",
    "note to self was a bad idea",
    "the note about tags is long",
    "pin is a good word",
    "delete is scary",
    "what does remove #books do",
    "is a #books tag a good idea",
    "delete the #books tag",
]


@pytest.mark.parametrize("text", sorted(POSITIVE))
def test_the_phrasing_is_the_act(text):
    found = commands.read(text, NOW)
    assert found and found["intent"] == POSITIVE[text], (text, found)


@pytest.mark.parametrize("text", NEGATIVE)
def test_the_sentence_is_not_an_act(text):
    found = commands.read(text, NOW)
    assert found is None or found["intent"] not in {"new_note", "delete", "append", "pin"}, (text, found)


def test_the_tables_hold_ten_or_more():
    assert len(POSITIVE) >= 10 and len(NEGATIVE) >= 8
