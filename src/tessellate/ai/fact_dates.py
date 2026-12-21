"""The dates a reply's facts carry, and the spans between them (moved out of `fact_check`): a date with no year is
the year that puts it nearest now, and the spans a fact's dates make let a model's "in 2 days" be checked."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from tessellate.ai import recognise

_MONTHS = recognise.MONTH_NAMES

_MONTH_NUMBER = {name: n + 1 for n, name in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
_MONTH_WORD = "|".join(sorted(_MONTHS, key=len, reverse=True))
_AT_TIME = r"(?:,?\s+(?:at\s+)?(\d{1,2})(?::(\d\d))?\s*(am|pm)?\b)?"
#: "Monday 12 October at 9am", "28 Oct", "Oct 28, 2026", "2026-10-28 09:00".
_DAY_FIRST = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_WORD})\b(?:,?\s+(\d{{4}}))?{_AT_TIME}")
_MONTH_FIRST = re.compile(rf"\b({_MONTH_WORD})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?")
_ISO = re.compile(r"\b(\d{4})-(\d\d)-(\d\d)(?:[t ](\d\d):(\d\d))?")


def _clock_hour(m: re.Match) -> int | None:
    """The 24-hour hour a `_DAY_FIRST` match names, or None for no time."""
    hour = int(m[4]) if m[4] and (m[5] or m[6]) else None
    if hour is not None and m[6]:
        hour = hour % 12 + (12 if m[6] == "pm" else 0)
    return hour


#: A yearless date whose other reading is no more than this much farther from now than the nearest one has no clear
#: year: "20 April" in November is 160 days ahead or 205 back. Both stand then; "5 January" (55 or 310) has one.
_YEAR_DOUBT = timedelta(days=90)


def _add_moment(found: list[tuple[datetime, bool]], now: datetime, year: int | None, month: int, day: int, hour: int | None, minute: int, other: list[datetime | None] | None = None) -> None:
    """A date into `found`; with no year, the year that puts it nearest `now`. When the year is a guess (`_YEAR_DOUBT`),
    the next-nearest reading goes into `other`, as the same date's alternative at the same index."""
    years = (year,) if year else (now.year - 1, now.year, now.year + 1)
    tries = sorted((datetime(y, month, day, hour or 0, minute) for y in years if _valid(y, month, day)), key=lambda m: abs(m - now))
    if tries:
        found.append((tries[0], hour is not None))
        if other is not None:
            second = tries[1] if len(tries) > 1 and not year and abs(tries[1] - now) - abs(tries[0] - now) <= _YEAR_DOUBT else None
            other.append(second)


def _moments(text: str, now: datetime, other: list[datetime | None] | None = None) -> list[tuple[datetime, bool]]:
    """The dates a text carries, as (when, whether it names a time of day).
    A date with no year is the year that puts it nearest to `now`; `other`, if given, gets one entry per date: its
    other reading when the year is a guess (`_YEAR_DOUBT`), else None."""
    found: list[tuple[datetime, bool]] = []

    def add(year: int | None, month: int, day: int, hour: int | None = None, minute: int = 0) -> None:
        _add_moment(found, now, year, month, day, hour, minute, other)

    lowered = (text or "").lower()
    for m in _ISO.finditer(lowered):
        add(int(m[1]), int(m[2]), int(m[3]), int(m[4]) if m[4] else None, int(m[5] or 0))
    for m in _DAY_FIRST.finditer(lowered):
        add(int(m[3]) if m[3] else None, _MONTH_NUMBER[m[2][:3]], int(m[1]), _clock_hour(m), int(m[5] or 0))
    for m in _MONTH_FIRST.finditer(lowered):
        add(int(m[3]) if m[3] else None, _MONTH_NUMBER[m[1][:3]], int(m[2]))
    return found


def _valid(year: int, month: int, day: int) -> bool:
    try:
        datetime(year, month, day)
    except ValueError:
        return False
    return True


def dated_spans(facts: str, now: datetime | None) -> list[float]:
    """The spans the dates in the facts make, in minutes: each date from
    `now`, each from each, by the clock where it names a time and by the
    calendar day where it does not ("in 2 days" for a date two days off)."""
    if now is None:
        return []
    # The facts' dates are wall-clock dates with no zone; `user_now` is
    # aware, so compare on the user's wall clock.
    now = now.replace(tzinfo=None)
    other: list[datetime | None] = []
    moments = _moments(facts, now, other)
    out: list[float] = []

    def spans_between(dates: list[tuple[datetime, bool]]) -> None:
        points = [(now, True)] + dates
        for a in range(len(points)):
            for b in range(a + 1, len(points)):
                first, second = points[a][0], points[b][0]
                out.append(abs((second - first).total_seconds()) / 60)
                out.append(abs((second.date() - first.date()).days) * 1440.0)

    spans_between(moments)
    #: A date whose year is a guess is read the other way too, one date at a time: the two readings are alternatives,
    #: so a span from one to the other ("1 year") is no span the facts carry.
    for index, alternative in enumerate(other):
        if alternative is not None:
            spans_between([*moments[:index], (alternative, moments[index][1]), *moments[index + 1 :]])
    return out
