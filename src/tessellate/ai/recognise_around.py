"""A unit of days around a named day: "the week of 11 November", "the
weekend before Friday", "the fortnight after the 3rd", "the month before
11 November" (ledger L-chat-315), and the words a window leaves around it
("during that period"), which are never a subject.

`recognise_windows` reads the phrase and the day; this works out the span.
It imports nothing from the readers, so the pair is acyclic.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

from tessellate.core.lazyre import lazy_compile

AROUND_RX = lazy_compile(r"(?:(?:in|during|over|throughout|through) )?(?:the )?(week|weekend|week-end|fortnight|month) (of|before|after|following|around|leading up to) (.+)")
#: How far each unit reaches either side of its day, for "around".
_HALF = {"week": 3, "fortnight": 7, "month": 15}
_ONE = timedelta(days=1)


def _month_end(day: date) -> date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def _same_day_months_on(day: date, months: int) -> date:
    """The same day of the month `months` on (or back), or that month's last day."""
    index = day.year * 12 + day.month - 1 + months
    first = date(index // 12, index % 12 + 1, 1)
    return first.replace(day=min(day.day, _month_end(first).day))


def _saturday_on_or_after(day: date) -> date:
    return day - _ONE if day.weekday() == 6 else day + timedelta(days=(5 - day.weekday()) % 7)


def _weekend(word: str, day: date) -> tuple[date, date, str]:
    if word == "of":
        saturday = _saturday_on_or_after(day)
    elif word in ("before", "leading up to"):
        saturday = day - timedelta(days=(day.weekday() - 5) % 7 or 7)
    else:
        saturday = _saturday_on_or_after(day + _ONE)
    return saturday, saturday + _ONE, "week"


def unit_around(unit: str, word: str, day: date) -> tuple[date, date, str]:
    """The span of `unit` that `word` puts beside `day`: "of" holds the day,
    "before" and "leading up to" end the day before it, "after" and
    "following" start the day after it, "around" sits either side."""
    unit = "weekend" if unit == "week-end" else unit
    if unit == "weekend":
        return _weekend(word, day)
    if word == "of":
        if unit == "month":
            return day.replace(day=1), _month_end(day), "month"
        monday = day - timedelta(days=day.weekday())
        return monday, monday + timedelta(days=6 if unit == "week" else 13), "week" if unit == "week" else "day"
    length = {"week": timedelta(days=7), "fortnight": timedelta(days=14)}
    if word in ("before", "leading up to"):
        return (_same_day_months_on(day, -1) if unit == "month" else day - length[unit]), day - _ONE, "day"
    if word in ("after", "following"):
        return day + _ONE, (_same_day_months_on(day, 1) if unit == "month" else day + length[unit]), "day"
    return day - timedelta(days=_HALF[unit]), day + timedelta(days=_HALF[unit]), "day"


#: What a window leaves when it is said around its phrase ("during that period
#: last week", "the whole week of 11 November"): words about the span itself,
#: never a subject to search for or to quote back.
_WINDOW_LEFTOVER = lazy_compile(
    r"(?:(?:in|during|over|for|at|within|throughout|across|on)\s+)?(?:(?:that|this|the|those|these|a)\s+)?(?:whole\s+|entire\s+)?"
    r"(?:period|time|times|week|weeks|weekend|fortnight|month|months|day|days|span|stretch|window)", re.I)


def only_window_leftover(text: str) -> bool:
    """Whether `text` holds nothing but the words around a window ("during
    that period", "the whole week")."""
    return bool(_WINDOW_LEFTOVER.fullmatch(" ".join((text or "").split()).strip(" ,.?")))
