"""One stretch of days for every figure: the Statistics page's period control and the days a question names
(owner, 2026-12-22). A `Period` is whole days on the person's own clock, both ends in it, and knows the days it is
fairly set against: this week's first three days against last week's first three, never against all seven.

The dates in a sentence are read by `ai/recognise.py`, the one reader of date words; this module only turns what it
found into days, and days back into words the same reader reads (`words`), so a question said in full can be asked again.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from tessellate.core.calendar_words import localised_days

#: The recogniser's "before June" starts here; a period with no first day is what it means.
_OPEN_START = date(1971, 1, 1)
KEYS = ("week", "month", "year", "all", "range")


@dataclass(frozen=True)
class Period:
    """`first` None is "since the beginning"; `last` is never after today. `grain` is the calendar unit the days were
    named by ("week", "month", "year", "day"; "" for a plain range, "all" for the whole notebook), `whole` whether that
    unit has ended."""

    first: date | None
    last: date
    grain: str = ""
    whole: bool = True

    def holds(self, day: date | None) -> bool:
        if self.grain == ALL or day is None:
            return self.grain == ALL
        return (self.first is None or day >= self.first) and day <= self.last

    @property
    def days(self) -> int:
        return 0 if self.first is None else (self.last - self.first).days + 1

    def before(self) -> Period | None:
        """The same stretch one step back: the same days of last week, the same dates of last month."""
        if self.first is None:
            return None
        if self.grain in ("month", "year"):
            back = 1 if self.grain == "month" else 12
            first = months_on(self.first, -back)
            last = first_of_next(first, back) - timedelta(days=1) if self.whole else months_on(self.last, -back)
            return Period(first, last, self.grain, self.whole)
        step = timedelta(days=7 if self.grain == "week" else self.days)
        if self.grain != "week" and self.first.day == 1 and (self.last + timedelta(days=1)).day == 1:
            months = _months_in(self.first, self.last)
            first = months_on(self.first, -months)
            return Period(first, self.first - timedelta(days=1), "", True)
        return Period(self.first - step, self.last - step, self.grain, self.whole)


def unit_before(period: Period) -> Period | None:
    """The whole unit before this one: "and the year before" a year still going is all of last year."""
    if period.first is None or period.whole or period.grain not in ("week", "month", "year"):
        return period.before()
    whole = first_of_next(period.first, 1 if period.grain == "month" else 12) - timedelta(days=1)
    return Period(period.first, period.first + timedelta(days=6) if period.grain == "week" else whole, period.grain).before()


def _months_in(first: date, last: date) -> int:
    return (last.year - first.year) * 12 + last.month - first.month + 1


def months_on(day: date, months: int) -> date:
    """`day` moved by whole months, its number kept where the month has it (31 March back one is 28 February)."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def first_of_next(first: date, months: int = 1) -> date:
    return months_on(first.replace(day=1), months)


def week_first(day: date, first_day: int = 0) -> date:
    return day - timedelta(days=(day.weekday() - first_day) % 7)


#: The whole notebook: things with no day of their own, and a reminder still to come, are in it too.
ALL = "all"


def named(key: str, today: date, first_day: int = 0, start: date | None = None, end: date | None = None) -> Period:
    """The page control's period: `week`, `month` and `year` so far, `all`, or the `range` chosen."""
    if key == "week":
        return Period(week_first(today, first_day), today, "week", (today - week_first(today, first_day)).days == 6)
    if key == "month":
        return Period(today.replace(day=1), today, "month", first_of_next(today) - timedelta(days=1) == today)
    if key == "year":
        return Period(date(today.year, 1, 1), today, "year", today == date(today.year, 12, 31))
    if key == "range" and (start or end):
        first, last = (min(start, end), max(start, end)) if start and end else (start, end or today)
        first, last = min(first, today) if first else None, min(last, today)
        return of_days(first, last, today, first_day)
    return Period(None, today, ALL)


def _units(first: date, first_day: int) -> tuple[tuple[str, date, date], ...]:
    """The calendar units `first` falls in, each with its first and last day; the first that fits names a stretch."""
    month, year, week = first.replace(day=1), date(first.year, 1, 1), week_first(first, first_day)
    return (
        ("month", month, first_of_next(month) - timedelta(days=1)),
        ("year", year, date(first.year, 12, 31)),
        ("week", week, week + timedelta(days=6)),
    )


def of_days(first: date | None, last: date, today: date, first_day: int = 0) -> Period:
    """The period these days are, given the unit they fill, if they fill one ("1 to 30 June" is June) or fill it so
    far."""
    if first is None or first < _OPEN_START:
        return Period(None, last)
    last = min(last, today)
    if first == last:
        return Period(first, last, "day")
    for grain, start, end in _units(first, first_day):
        if first == start and (last == end or last == today < end):
            return Period(first, last, grain, last == end)
    return Period(first, last)


def of_span(first: date, last: date, grain: str, today: date, first_day: int = 0) -> Period:
    """A stretch the recogniser read. Its weeks start on Monday; the person's may not."""
    if grain == "week" and first == week_first(first) and (last - first).days <= 6:
        back = (week_first(today) - week_first(first)).days
        first = week_first(today, first_day) - timedelta(days=back)
        last = first + timedelta(days=6)
        return Period(first, min(last, today), "week", last <= today)
    period = of_days(first, last, today, first_day)
    if grain in ("month", "year") and period.first and period.grain != grain and _is_unit(first, last, grain):
        return Period(period.first, period.last, grain, last <= today)
    if first == today and last >= today:
        return Period(today, today, "day")
    return period


def ahead(first: date, last: date, first_day: int = 0) -> Period:
    """Days still to come, whole: what a reminder is due in ("next month"). Nothing else is counted there."""
    return of_days(first, last, last, first_day)


def opened(first: date | None, last: date | None, today: date, first_day: int = 0) -> Period:
    """The days in a figure's address (`stats_phrase.opens`), as the period the figure was counted over."""
    if last is None:
        return Period(None, today, ALL) if first is None else of_days(first, today, today, first_day)
    if first is None:
        return Period(None, last)
    first, last = min(first, last), max(first, last)
    return ahead(first, last, first_day) if last > today else of_days(first, last, today, first_day)


def _is_unit(first: date, last: date, grain: str) -> bool:
    span = 1 if grain == "month" else 12
    return first.day == 1 and last == first_of_next(first, span) - timedelta(days=1)


def day_words(day: date, year: bool = True) -> str:
    return localised_days(f"{day.day} {day:%B}" + (f" {day.year}" if year else ""))


def _unit_words(period: Period, today: date, first_day: int) -> str:
    """"this week", "in June 2026", "in 2025": a week, a month or a year that is whole or runs to today, else ""."""
    first = period.first
    if not period.whole and period.last != today:
        return ""
    if period.grain == "month":
        return "this month" if (first.year, first.month) == (today.year, today.month) else f"in {first:%B} {first.year}"
    if period.grain == "year":
        return "this year" if first.year == today.year else f"in {first.year}"
    if period.grain == "week":
        return {0: "this week", 1: "last week", -1: "next week"}.get((week_first(today, first_day) - first).days // 7, "")
    return ""


def words(period: Period, today: date, first_day: int = 0) -> str:
    """The days in words the recogniser reads back to the same days: "in June 2026", "last week", "since 3 March 2026".
    "" for all time."""
    first, last = period.first, period.last
    if first is None:
        return "" if period.grain == ALL else f"before {day_words(last + timedelta(days=1))}"
    if period.grain == "day" or first == last and period.grain not in ("week", "month", "year"):
        ago = (today - first).days
        return {0: "today", 1: "yesterday"}.get(ago) or f"on {day_words(first)}"
    if named_unit := _unit_words(period, today, first_day):
        return named_unit
    if last == today:
        return f"since {day_words(first)}"
    return f"between {day_words(first)} and {day_words(last)}"


def span_words(period: Period, today: date) -> str:
    """The days themselves, for the line under the page's control: "Mon 12 to Wed 14 October"."""
    first, last = period.first, period.last
    if period.grain == ALL:
        return "All of it"
    if first is None:
        return f"Up to {day_words(last, last.year != today.year)}"
    year = first.year != today.year or last.year != today.year
    if first == last:
        return f"{first:%a} {day_words(first, year)}"
    if (first.year, first.month) == (last.year, last.month):
        return localised_days(f"{first:%a} {first.day} to {last:%a} {last.day} {last:%B}" + (f" {last.year}" if year else ""))
    return f"{day_words(first, year)} to {day_words(last, year)}"


def against_words(period: Period, today: date, first_day: int = 0) -> str:
    """What the change is measured against, in words: "the same days last week", "May 2026"."""
    back = period.before()
    if back is None:
        return ""
    if period.grain == "day":
        return {1: "yesterday"}.get((today - back.last).days) or day_words(back.last, back.last.year != today.year)
    if not period.whole:
        return {
            "week": "the same days last week", "month": f"the same days in {back.first:%B}", "year": f"the same days in {back.first.year}",
        }.get(period.grain) or span_words(back, today)
    said = words(back, today, first_day)
    if period.grain in ("month", "year"):
        return said.removeprefix("in ")
    return said if said == "last week" else span_words(back, today)
