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
_ONES = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth")
_TEENS = ("tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth")
#: "the first" to "the thirty-first": a day of the month, a place in a list.
ORDINALS = {word: n for n, word in enumerate(
    (*_ONES, *_TEENS, "twentieth", *(f"twenty-{one}" for one in _ONES), "thirtieth", "thirty-first"), start=1)}
#: A place in a list, "the last" counted from its end.
PLACES_IN_LIST = {**ORDINALS, "last": -1}
#: "2026-03-02" within a text.
ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


#: Whether the person reads a date month first ("April 3"). Day first until the reader of dates puts its own answer here
#: (`ai/recognise.py`), so a layer that only says a day need not import the reader.
reads_month_first = [lambda: False]

_MONTHS_SAID = MONTH_ALT + "|" + "|".join(name for name in MONTHS_SHORT if name not in MONTHS)
_DAY_FIRST = re.compile(r"\b(\d{1,2}) (" + _MONTHS_SAID + r")(?: (\d{4}))?\b")
#: One range: its first day moves with the month, never "16 to December 22".
_DAY_RANGE = re.compile(r"\b(?P<a>\d{1,2}) (?P<join>to(?: (?:Mon|Tue|Wed|Thu|Fri|Sat|Sun))?|and) (?P<b>\d{1,2}) (?P<month>" + _MONTHS_SAID + r")(?: (?P<year>\d{4}))?\b")


#: A link's note name (not the words it is shown as, `[[name|words]]`), or a file it embeds.
_LINK_NAME = re.compile(r"!?\[\[(?:[^\[\]\n|]{1,300}(?=\|)|[^\[\]\n]{1,300}\]\])")


def without_link_names(text: str) -> str:
    """`text` with each link's name blanked to a word of the same length, so every offset stays. A day or a sum in
    there is the linked note's, not one this note says."""
    return _LINK_NAME.sub(lambda m: "x" * len(m[0]), text) if "[[" in text else text


def month_first_days(text: str) -> str:
    """"3 April 2025" said the way a month-first locale reads it: "April 3, 2025"
    (CHAT_PLAN decision 43). Only a day the app measured goes through here; a
    note's own words are never reordered."""
    text = _DAY_RANGE.sub(lambda m: f"{m['month']} {m['a']} {m['join']} {m['b']}" + (f", {m['year']}" if m["year"] else ""), text)
    return _DAY_FIRST.sub(lambda m: f"{m.group(2)} {m.group(1)}" + (f", {m.group(3)}" if m.group(3) else ""), text)


def localised_days(text: str) -> str:
    """`text` with its days said the way the person's date order reads them: month
    first for en-US or Settings, Dates like 3/4 mean, Month first; day first otherwise."""
    return month_first_days(text) if reads_month_first[0]() else text


def month_said(day: date, today: date) -> str:
    """"December", or "December 2025" when it is not this year's."""
    return MONTHS[day.month - 1] + ("" if day.year == today.year else f" {day.year}")


def day_said(day: date, today: date) -> str:
    """"8 December", or "8 December 2025" when it is not this year's, in the person's own order."""
    return localised_days(f"{day.day} {month_said(day, today)}")


def short_said(day: date, *, with_day: bool = True) -> str:
    """"8 Dec 2026", or "Dec 2026": a label under a mark, which is read alone, so it holds its year."""
    return localised_days((f"{day.day} " if with_day else "") + f"{MONTHS_SHORT[day.month - 1]} {day.year}")

#: Days in each span, as a round number: a chart's scale and a date a snippet counts back by.
DAYS_IN = {"day": 1, "week": 7, "month": 30, "year": 365}
