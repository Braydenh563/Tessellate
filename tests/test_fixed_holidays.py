"""The days kept on one fixed date are read by every name they are typed by: "halloween party at 7" and "dinner on
valentine's day" read no date although the app knew the names."""

from datetime import date, datetime

import pytest

from tessellate.ai import recognise_reminders as reminders
from tessellate.ai.recognise_holidays import HOLIDAY_NAMES, HOLIDAYS

NOW = datetime(2026, 9, 20, 8, 0)


@pytest.mark.parametrize("said, day", [
    ("halloween party at 7", date(2026, 10, 31)),
    ("dinner on valentine's day", date(2027, 2, 14)),
    ("dinner on valentine\u2019s day", date(2027, 2, 14)),
    ("call mum on april fools day", date(2027, 4, 1)),
    ("xmas lunch at 1pm", date(2026, 12, 25)),
    ("guy fawkes night at 8pm", date(2026, 11, 5)),
])
def test_the_day_is_read(said, day):
    assert reminders.parse_reminder_text(said, NOW)["due_at"].date() == day


def test_a_holiday_naming_the_thing_stays_in_the_words():
    assert reminders.parse_reminder_text("buy halloween costume tomorrow", NOW)["text"] == "Buy halloween costume"


def test_every_fixed_day_is_found_in_a_sentence():
    import re

    for name in HOLIDAYS:
        assert re.fullmatch(HOLIDAY_NAMES, name), name
