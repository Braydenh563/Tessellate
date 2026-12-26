"""Dates people write in plain words that a note's reader missed (free roam, 2026-12-26).

"Boiler serviced today, again in a year", "send the quote by Wednesday" and "MOT due in March" stored no date at all, so
the Timeline, the promises and what the notes hold for later knew nothing of them.
"""

from __future__ import annotations

from datetime import date, time

import pytest

from tessellate.entry import timewords

#: A Saturday.
NOW = date(2026, 12, 26)


def _one(text: str) -> tuple:
    found = timewords.find(text, NOW)
    assert len(found) == 1, found
    return found[0].at, found[0].precision, found[0].time


@pytest.mark.parametrize(
    ("text", "at", "precision", "clock"),
    [
        ("Service it again in a year", date(2027, 12, 26), "month", None),
        ("Repaint the shed in 5 years", date(2031, 12, 26), "month", None),
        ("We moved here two years ago", date(2024, 12, 26), "month", None),
        ("Send Priya the sensor quote by Wednesday", date(2026, 12, 30), "day", None),
        ("Hand it in before Friday", date(2027, 1, 1), "day", None),
        ("MOT due in March", date(2027, 3, 1), "month", None),
        ("The lease ends in December", date(2027, 12, 1), "month", None),
        ("Dentist Thursday 10am", date(2026, 12, 31), "minute", time(10, 0)),
        ("Dentist Thursday at 10", date(2026, 12, 31), "minute", time(10, 0)),
    ],
)
def test_a_day_to_come_is_read(text, at, precision, clock):
    assert _one(text) == (at, precision, clock)


def test_a_day_that_went_is_behind():
    assert _one("Finished the report by Wednesday")[0] == date(2026, 12, 23)
    assert _one("Thursday 10am we met the surveyor")[0] == date(2026, 12, 24)


@pytest.mark.parametrize(
    "text",
    [
        "In March we went to Wales",  # which March, nobody can say
        "Best result in three years of trying",
        "We sat at 3 tables",
        "What comes next may be harder",
        "Bring the Monday file",
        "Thursday 4 people came",
    ],
)
def test_words_that_name_no_day_stay_unread(text):
    assert timewords.find(text, NOW) == []
