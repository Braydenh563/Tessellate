"""Typed the quick way, read the same (L-chat-7963): "i told lena id send her the pics" is a promise, as it is with its
capitals and apostrophes, and two promises in one sentence are two."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import plain_typing, promises_read


@pytest.mark.parametrize(("typed", "whole"), [
    ("i told her id send it tmrw", "I told her I'd send it tomorrow"),
    ("i didnt book it n im late", "I didn't book it and I'm late"),
    ("ill call the vet", "I'll call the vet"),
    ("skip tomorrows long run", "skip tomorrow's long run"),
    ("Whats left", "What's left"),
])
def test_quick_typing_is_spelled_out(typed, whole):
    assert plain_typing.spelled(typed) == whole


@pytest.mark.parametrize("kept", ["my photo id card", "the dog is ill call the vet", "show the user id", "vitamin n 5", "section i.e. two", "the id column is send only", "we were there"])
def test_a_word_of_its_own_is_left_alone(kept):
    assert plain_typing.spelled(kept) == kept


def _made(text: str) -> list[tuple]:
    return [(line.side, line.who, line.what) for line in promises_read.read_note(text, datetime(2026, 12, 27)) if line.kind == "makes"]


@pytest.mark.parametrize(("typed", "made"), [
    ("i told lena id send her the holiday pics by friday, and im waiting on tom for the budget", [("mine", "Lena", "Send the holiday pics"), ("theirs", "Tom", "The budget")]),
    ("told mark ill send the deck tomorrow", [("mine", "Mark", "Send the deck")]),
    ("tom owes me the budget", [("theirs", "Tom", "The budget")]),
    ("i told everyone id bring cake", []),
    ("I promised Priya I'd send the budget and I owe Sam a call", [("mine", "Priya", "Send the budget"), ("mine", "Sam", "A call")]),
])
def test_a_promise_typed_small_is_one(typed, made):
    assert _made(typed) == made


def test_each_promise_of_one_sentence_has_its_own_mark():
    lines = promises_read.read_note("i told lena id send her the pics, and im waiting on tom for the budget", datetime(2026, 12, 27))
    assert len({promises_read.key_of(line.quote) for line in lines}) == 2
