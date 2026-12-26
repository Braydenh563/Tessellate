"""A part of the day said after a repeat's day is its time, not a word of the reminder.

"bins every tuesday night" was saved weekly at 9:00 as "Bins night".
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai.reminder_parser import read_by_rule

NOW = datetime(2026, 12, 26, 15, 0)


@pytest.mark.parametrize(
    ("said", "words", "due"),
    [
        ("bins every tuesday night", "Bins", datetime(2026, 12, 29, 20, 0)),
        ("bins every tuesday at night", "Bins", datetime(2026, 12, 29, 20, 0)),
        ("water plants mondays evening", "Water plants", datetime(2026, 12, 28, 18, 0)),
        ("call gran every sunday evening", "Call gran", datetime(2026, 12, 27, 18, 0)),
        ("yoga every monday in the morning", "Yoga", datetime(2026, 12, 28, 9, 0)),
        ("bins every tuesday night at 9", "Bins", datetime(2026, 12, 29, 21, 0)),
    ],
)
def test_the_day_part_is_the_repeats_time(said, words, due):
    got = read_by_rule(said, NOW, None, pair=True)
    assert (got["text"], got["due_at"], got["recurring"]) == (words, due, "weekly")


def test_a_night_that_is_the_thing_is_kept():
    got = read_by_rule("movie night every friday", NOW, None, pair=True)
    assert got["text"] == "Movie night"
