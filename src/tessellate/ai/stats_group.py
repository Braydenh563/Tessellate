"""A count split up: by month, by weekday, by category (owner, 2026-12-22). Each `Bar` carries the days and the
narrowing it is of, so what a bar opens is exactly what it counts. The page's charts and the ask box's are these."""

from __future__ import annotations

import calendar
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import date, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import stats_book, stats_period
from tessellate.ai.stats_book import Book, Item, Narrow
from tessellate.ai.stats_period import Period

TIMES = ("day", "week", "month", "year")
CLOCKS = ("weekday", "hour")
NAMES = {"category": "categories", "tag": "tags", "person": "people", "place": "places"}


@dataclass(frozen=True)
class Bar:
    label: str
    value: int
    period: Period
    narrow: Narrow


def grouped(book: Book, session: Session, key: str, period: Period, narrow: Narrow, by: str, first_day: int = 0) -> list[Bar]:
    """The bars of one thing split `by`: in time order with the empty ones drawn, or names most first."""
    found = stats_book.items(book, session, key, period, narrow)
    if by in NAMES:
        return _by_name(book, session, key, period, narrow, by, found)
    if by in TIMES:
        return _by_time(book, session, key, period, narrow, by, found, first_day)
    return _by_clock(book, session, key, period, narrow, by, first_day)


def _measured(key: str, items: Iterable[Item]) -> int:
    return stats_book.value(stats_book.THINGS[key], list(items))


def _by_name(book: Book, session: Session, key: str, period: Period, narrow: Narrow, by: str, found: list[Item]) -> list[Bar]:
    field, drawn = stats_book.DRAWN[NAMES[by]]
    piles: dict[str, list[Item]] = defaultdict(list)
    for item in found:
        if item.note in book.facts:
            for name in drawn(book.facts[item.note], book):
                piles[name].append(item)
    counts = Counter({name: _measured(key, pile) for name, pile in piles.items()})
    return [Bar(name, n, period, replace(narrow, **{field: name})) for name, n in stats_book.ranked(counts) if n]


def _by_time(book: Book, session: Session, key: str, period: Period, narrow: Narrow, by: str, found: list[Item], first_day: int) -> list[Bar]:
    """Every bucket from the period's first day (or the first item) to its last, the empty ones too: a gap is a fact."""
    days = [item.at.date() for item in dated(book, session, key, period, narrow, found)]
    if not days:
        return []
    first = period.first or min(days)
    last = max(period.last, max(days))
    spans = [Period(max(a, first), min(b, last), by if a >= first and b <= last else "", b <= last) for a, b in _buckets(first, last, by, first_day)]
    if stats_book.THINGS[key].through or key in stats_book.ONCE:  # a note in two months is one note in each
        values = [_measured(key, stats_book.items(book, session, key, span, narrow)) for span in spans]
    else:
        piles: dict[int, list[Item]] = defaultdict(list)
        place = _placer(spans)
        for item in found:
            if item.at is not None:
                piles[place(item.at.date())].append(item)
        values = [_measured(key, piles[i]) for i in range(len(spans))]
    return [Bar(_label(span, by), value, span, narrow) for span, value in zip(spans, values, strict=True)]


def dated(book: Book, session: Session, key: str, period: Period, narrow: Narrow, found: list[Item]) -> list[Item]:
    """The items with a day: a tag has none of its own, so its days are its notes'."""
    base = stats_book.items(book, session, "notes", period, narrow) if stats_book.THINGS[key].through else found
    return [item for item in base if item.at is not None]


def _placer(spans: list[Period]) -> Callable[[date], int]:
    from bisect import bisect_right  # noqa: PLC0415

    starts = [span.first for span in spans]
    return lambda day: bisect_right(starts, day) - 1


def _buckets(first: date, last: date, by: str, first_day: int) -> list[tuple[date, date]]:
    start = {"day": first, "week": stats_period.week_first(first, first_day), "month": first.replace(day=1), "year": date(first.year, 1, 1)}[by]
    out = []
    while start <= last:
        after = start + timedelta(days=1 if by == "day" else 7) if by in ("day", "week") else stats_period.first_of_next(start, 1 if by == "month" else 12)
        out.append((start, after - timedelta(days=1)))
        start = after
    return out


def _label(span: Period, by: str) -> str:
    first = span.first
    return {"day": f"{first.day} {first:%b %Y}", "week": f"{first.day} {first:%b %Y}", "month": f"{first:%b %Y}", "year": str(first.year)}[by]


def _by_clock(book: Book, session: Session, key: str, period: Period, narrow: Narrow, by: str, first_day: int) -> list[Bar]:
    if by == "weekday":
        places = [((first_day + i) % 7, calendar.day_name[(first_day + i) % 7]) for i in range(7) if not narrow.weekdays or (first_day + i) % 7 in narrow.weekdays]
        narrowed = [(name, replace(narrow, weekdays=(day,))) for day, name in places]
    else:
        narrowed = [(f"{hour:02}:00", replace(narrow, hours=(hour,))) for hour in range(24) if not narrow.hours or hour in narrow.hours]
    return [Bar(name, _measured(key, stats_book.items(book, session, key, period, one)), period, one) for name, one in narrowed]
