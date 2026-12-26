"""L-general-3281: a reminder keeps "standup", "signup" and their like as one word."""

from __future__ import annotations

import pytest

from tessellate.ai import reminder_parser


@pytest.mark.parametrize("word", ["standup", "signup", "catchup", "washup", "dropoff", "signoff", "sitdown", "tidyup", "writeup", "checkin"])
def test_a_joined_word_is_left_whole(word):
    assert reminder_parser.worded(reminder_parser.heard(f"{word} with Sam")) == f"{word.capitalize()} with Sam"


def test_words_run_together_are_still_parted():
    assert reminder_parser.worded(reminder_parser.heard("feed thecat")) == "Feed the cat"
