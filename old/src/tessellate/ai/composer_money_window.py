"""The window a money question names: a month of a year, or a span of days, and which notes fall in it.

Split from `composer_money` (line cap); that module re-exports these names.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import NamedTuple

from tessellate.ai import recognise


def _month_asked(rest: str, today: date) -> int | None:
    rest = rest.lower()
    if "this month" in rest:
        return today.month
    if "last month" in rest:
        return 12 if today.month == 1 else today.month - 1
    #: "may" only after "in": "how much may I have spent" names no month.
    named = [w for w in re.findall(r"(?:(?:in|during|for|on) )?\b([a-z]+)", rest) if w in recognise.MONTH_NAMES and w != "may"]
    named += [w for w in re.findall(r"(?:in|during|for) (may)\b", rest)]
    return recognise._MONTHS[named[0]] if named else None  # noqa: SLF001


class _Win(NamedTuple):
    """The window a question names: a month of a year, or a span of days."""

    month: int | None = None
    span: tuple | None = None
    said: str = ""
    year: int | None = None


def _note_month(view) -> tuple[int | None, int | None]:  # noqa: ANN001
    """(year, month) a note's title names ("Spending October"): its month,
    in the year it was written, or the one before when the month is later
    than the day it was written ("December" written on 2 January)."""
    named = [recognise._MONTHS[w] for w in re.findall(r"[a-z]+", str(view.title).lower()) if w in recognise.MONTH_NAMES]  # noqa: SLF001
    if not named:
        return None, None
    month, written = named[0], view.written
    return (written.year - (1 if month > written.month + 1 else 0) if written else None), month


def _month_dates(views: list, month: int) -> list[date]:
    """The months of `month` the notes are of, as the first of each."""
    found = []
    for view in views:
        year, named = _note_month(view)
        if named == month and year:
            found.append(date(year, month, 1))
        elif named is None and view.written and view.written.month == month:
            found.append(date(view.written.year, month, 1))
    return found


def _year_of(rest: str, month: int, today: date, views: list) -> int:
    """The year a month asked means: the one said ("October 2025", "last
    year"), else the latest year the notes hold that month, else the most
    recent one that has begun."""
    low = rest.lower()
    if said := re.search(r"\b(20\d\d)\b", low):
        return int(said.group(1))
    if "last year" in low:
        return today.year - 1
    if "this year" in low or "this month" in low:
        return today.year
    if "last month" in low:
        return today.year - (1 if month > today.month else 0)
    held = [d.year for d in _month_dates(views, month) if d <= today]
    return max(held) if held else today.year - (1 if month > today.month else 0)


def _window_asked(rest: str, today: date, views: tuple | list = ()) -> _Win | None:
    """"in October", "this month", "last week", "this year": the notes that
    count, or None for all of them."""
    month = _month_asked(rest, today)
    if month is not None:
        year = _year_of(rest, month, today, list(views))
        return _Win(month=month, said=f"in {date(2000, month, 1):%B}" + (f" {year}" if year != today.year else ""), year=year)
    for _s, _e, phrase in recognise.find(rest.lower()):
        if got := recognise.span(phrase, today, "past"):
            return _Win(span=got, said=phrase.lower().strip())
    return None


def _in_month(view, month: int | None, year: int | None = None) -> bool:  # noqa: ANN001
    """Whether a note is of a month: by the month its title names, else by
    the day it was written; of the year asked, when one is."""
    if month is None:
        return True
    named_year, named = _note_month(view)
    if named is not None:
        return named == month and (year is None or named_year is None or named_year == year)
    return bool(view.written and view.written.month == month and (year is None or view.written.year == year))


def _months_of(first: date, last: date) -> set[tuple[int, int]]:
    months, day = set(), first.replace(day=1)
    while day <= last:
        months.add((day.year, day.month))
        day = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return months


def _in_window(view, win: _Win | None) -> bool:  # noqa: ANN001
    """Whether a note belongs to the window: by the month its title names,
    else by the day it was written."""
    if win is None:
        return True
    if win.span is None:
        return _in_month(view, win.month, win.year)
    first, last, grain = win.span
    year, named = _note_month(view)
    if named and grain in ("month", "year"):
        return (year, named) in _months_of(first, last) if year else named in {m for _y, m in _months_of(first, last)}
    return bool(view.written and first <= view.written <= last)
