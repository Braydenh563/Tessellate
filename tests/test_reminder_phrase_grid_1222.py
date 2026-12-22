"""Day words x time words x title shapes (hub 13, measured 2026-12-22).

"from 1 to 5", "from 1" and "for 1" with a day were kept in the title and set
to 9:00; "o'clock", "this afternoon" and "today in an hour" left words in the
title or asked which of two times. The box (`read_by_rule`) and chat
(`_read_when`) both read every cell."""

from datetime import datetime

import pytest

from tessellate.ai import commands_reminders, reminder_parser

#: A Tuesday, ten in the morning.
NOW = datetime(2026, 12, 22, 10, 0)

DAYS = {"today": 22, "tomorrow": 23, "this arvo": 22, "on friday": 25, "friday": 25}
AT_ONE = ["from 1 to 5", "from 1", "for 1", "at 1", "at 1 o'clock", "at one o'clock", "at one", "at 1 o\u2019clock",
          "at 1 this afternoon", "from 1pm", "from 1pm to 5pm"]
SHAPES = ["call mum {}", "remind me to call mum {}", "remind me {} to call mum"]


def _due(parsed):
    return parsed["due_at"] and parsed["due_at"].replace(tzinfo=None)


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("time", AT_ONE)
@pytest.mark.parametrize("day", DAYS)
def test_the_box_reads_one_oclock_on_the_day_said(day, time, shape):
    said = shape.format(f"{day} {time}")
    parsed = reminder_parser.read_by_rule(said, NOW)
    assert parsed is not None, said
    assert (parsed["text"], _due(parsed), parsed.get("ask", "")) == ("Call mum", datetime(2026, 12, DAYS[day], 13), ""), said


@pytest.mark.parametrize("time", AT_ONE)
@pytest.mark.parametrize("day", DAYS)
def test_chat_reads_the_same_time(day, time):
    said = f"call mum {day} {time}"
    _, parsed = commands_reminders._read_when(said, NOW, None)
    assert parsed is not None, said
    assert _due(parsed) == datetime(2026, 12, DAYS[day], 13), said
    #: Chat keeps a signed window in its words (L207).
    kept = " between 1pm and 5pm" if time == "from 1pm to 5pm" else ""
    assert parsed["text"].lower() == f"call mum{kept}", said


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("day", ["today", "later today", "this arvo", "this afternoon", "this morning", "tonight"])
@pytest.mark.parametrize("order", ["{day} {time}", "{time} {day}"])
@pytest.mark.parametrize("time,minute", [("in an hour", (11, 0)), ("in 20 minutes", (10, 20)), ("in half an hour", (10, 30))])
def test_an_offset_wins_over_a_word_for_today(day, order, time, minute, shape):
    said = shape.format(order.format(day=day, time=time))
    parsed = reminder_parser.read_by_rule(said, NOW)
    assert parsed is not None, said
    assert (parsed["text"], _due(parsed), parsed.get("ask", "")) == ("Call mum", datetime(2026, 12, 22, *minute), ""), said


@pytest.mark.parametrize(
    "said,title",
    [
        ("read pages from 3 to 5 tomorrow", "Read pages from 3 to 5"),
        ("book a table tomorrow for 1", "Book a table for 1"),
        ("get tickets friday for 2", "Get tickets for 2"),
        ("pick up the keys tomorrow from 1 Smith Street", "Pick up the keys from 1 Smith Street"),
        ("set the timer tomorrow for 1 hour", None),
    ],
)
def test_a_number_that_is_not_a_clock_stays_a_word(said, title):
    parsed = reminder_parser.read_by_rule(said, NOW)
    if title is None:
        assert parsed is None or _due(parsed) != datetime(2026, 12, 23, 13), said
    else:
        assert parsed["text"] == title, said
        assert _due(parsed).hour == 9, said


@pytest.mark.parametrize("said", ["call mum today in 2 days", "call mum tomorrow in an hour"])
def test_two_days_are_still_asked(said):
    assert reminder_parser.read_by_rule(said, NOW).get("ask"), said
