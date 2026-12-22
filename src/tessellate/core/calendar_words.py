"""The names of the months and the days of the week, in English, written once.

Not `calendar.month_name`: that follows the machine's locale, and the notes are
read and the answers written in English on every machine. Whoever reads or says
a date takes the names from here (`tests/test_one_source.py` fails a second
list). Imports nothing, so any layer may use it.
"""

from __future__ import annotations

from datetime import date

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
#: Monday first, as `date.weekday()` counts.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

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


def month_said(day: date, today: date) -> str:
    """"December", or "December 2025" when it is not this year's."""
    return MONTHS[day.month - 1] + ("" if day.year == today.year else f" {day.year}")


def day_said(day: date, today: date) -> str:
    """"8 December", or "8 December 2025" when it is not this year's."""
    return f"{day.day} {month_said(day, today)}"
