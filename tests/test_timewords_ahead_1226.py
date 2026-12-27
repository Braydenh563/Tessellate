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


def _read(text: str) -> list:
    return [(m.at, m.precision) for m in timewords.find(text, NOW)]


def test_a_month_with_a_year_is_read_and_keeps_its_year():
    """L-general-6700: "Next service due December 2027" beside "today" stored only today."""
    assert _read("Serviced today. Next service due December 2027.") == [(NOW, "day"), (date(2027, 12, 1), "month")]
    assert _read("Passport expires in May 2028") == [(date(2028, 5, 1), "month")]


def test_a_month_a_day_already_names_is_not_said_twice():
    """L-general-6700: "in six months. Next check-up is 9 June" read as "Jun, Jun 9"."""
    assert _read("Come back in six months. Next check-up is 9 June.") == [(date(2027, 6, 9), "day")]
    assert _read("Next year we move, on 3 March 2027.") == [(date(2027, 3, 3), "day")]
    assert _read("Last month we met. Today we meet again.") == [(date(2026, 11, 26), "month"), (NOW, "day")]


#: A Wednesday, with the month's end, a weekend and Christmas all still ahead.
MIDWEEK = date(2026, 12, 16)


@pytest.mark.parametrize(
    ("text", "phrase", "at", "until"),
    [
        ("Plant garlic by the end of the month", "the end of the month", date(2026, 12, 31), None),
        ("Finish the draft by the end of next month", "end of next month", date(2027, 1, 31), None),
        ("Tax return due end of January", "end of January", date(2027, 1, 31), None),
        ("Paint the fence this weekend", "this weekend", date(2026, 12, 19), date(2026, 12, 20)),
        ("Sam's party is on the 19th", "on the 19th", date(2026, 12, 19), None),
        ("See the dentist a week on Tuesday", "a week on Tuesday", date(2026, 12, 29), None),
        ("Back at work on Friday week", "Friday week", date(2026, 12, 25), None),
        ("Allotment meeting the first Monday of February", "the first Monday of February", date(2027, 2, 1), None),
        ("Invoice Dana by close of business Friday", "Friday", date(2026, 12, 18), None),
        ("Post the cards before Christmas", "Christmas", date(2026, 12, 25), None),
        ("Dinner at ours, New Year's Eve", "New Year's Eve", date(2026, 12, 31), None),
    ],
)
def test_a_day_the_reminder_box_reads_is_read_in_a_note_too(text, phrase, at, until):
    """The box on the Reminders page took each of these; the same words in a note stored nothing, or the wrong day
    ("this weekend" was the Monday before it, "a week on Tuesday" the Tuesday)."""
    found = timewords.find(text, MIDWEEK)
    assert [(m.phrase, m.at, m.until) for m in found] == [(phrase, at, until)]


@pytest.mark.parametrize("text", [
    "At the end of the day it is only a game", "Christmas list: socks, a jumper", "The flat is on the 3rd floor",
    "She won on the 2nd attempt", "On the 1st of every month the rent goes out",
])
def test_words_that_only_look_like_a_day_are_left(text):
    assert timewords.find(text, MIDWEEK) == []


def test_a_clock_beside_such_a_day_is_kept():
    [found] = timewords.find("Sam's party is on the 19th at 7pm", MIDWEEK)
    assert (found.at, found.precision, found.time) == (date(2026, 12, 19), "minute", time(19, 0))


def test_a_long_log_of_deadlines_asks_the_other_reader_a_few_times_only(monkeypatch):
    from tessellate.ai import recognise

    asked = []
    real = recognise.recognise
    monkeypatch.setattr(recognise, "recognise", lambda text, **how: asked.append(text) or real(text, **how))
    found = timewords.find("We should do it by the end of the month.\n" * 2000, MIDWEEK)
    assert (len(found), len(asked)) == (timewords.MAX_MENTIONS, timewords.MAX_MENTIONS)
