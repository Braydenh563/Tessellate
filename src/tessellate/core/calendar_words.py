"""The names of the months and the days of the week, in English, written once.

Not `calendar.month_name`: that follows the machine's locale, and the notes are
read and the answers written in English on every machine. Whoever reads or says
a date takes the names from here (`tests/test_one_source.py` fails a second
list). Imports nothing, so any layer may use it.
"""

from __future__ import annotations

import re
from datetime import date, time

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
#: Monday first, as `date.weekday()` counts.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

#: The time a day said with no clock means. Nine, until the running app puts the person's own reader here
#: (`ring_times`), so the readers of plain words ask for it without importing the app.
DAY_CLOCK = time(9)
usual_clock = [lambda: DAY_CLOCK]

MONTHS_LOWER = tuple(name.lower() for name in MONTHS)
WEEKDAYS_LOWER = tuple(name.lower() for name in WEEKDAYS)
#: "Jan" to "Dec".
MONTHS_SHORT = tuple(name[:3] for name in MONTHS)
MONTHS_SHORT_LOWER = tuple(name[:3] for name in MONTHS_LOWER)

#: The full names as one regular expression alternation; the lower-case ones are for text already lowered or a pattern with `re.I`.
MONTH_ALT = "|".join(MONTHS)
MONTH_ALT_LOWER = "|".join(MONTHS_LOWER)
WEEKDAY_ALT = "|".join(WEEKDAYS)
WEEKDAY_ALT_LOWER = "|".join(WEEKDAYS_LOWER)

#: Short or full, any case with `re.I`: "Sept", "december"; and "tuesday".
MONTH_ANY = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
WEEKDAY_ANY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"

#: A day's name or its short forms, as `date.weekday()` counts.
WEEKDAY_NUMBERS = {
    "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thurs": 3, "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}
#: First and last minute of each part of a day; an evening overlaps the end of the afternoon, as people say it.
DAY_PARTS = {"morning": (0, 12 * 60 - 1), "afternoon": (12 * 60, 18 * 60 - 1), "evening": (17 * 60, 24 * 60 - 1), "night": (18 * 60, 24 * 60 - 1)}
#: "the first" to "the tenth": a day of the month, a place in a list.
ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
}
#: A place in a list, "the last" counted from its end.
PLACES_IN_LIST = {**ORDINALS, "last": -1}
#: "2026-03-02" within a text.
ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def month_said(day: date, today: date) -> str:
    """"December", or "December 2025" when it is not this year's."""
    return MONTHS[day.month - 1] + ("" if day.year == today.year else f" {day.year}")


def day_said(day: date, today: date) -> str:
    """"8 December", or "8 December 2025" when it is not this year's."""
    return f"{day.day} {month_said(day, today)}"


def short_said(day: date, *, with_day: bool = True) -> str:
    """"8 Dec 2026", or "Dec 2026": a label under a mark, which is read alone, so it holds its year."""
    return (f"{day.day} " if with_day else "") + f"{MONTHS_SHORT[day.month - 1]} {day.year}"
