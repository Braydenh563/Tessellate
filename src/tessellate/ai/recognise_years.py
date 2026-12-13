"""Which year a year-less range sits in. Moved out of `recognise_windows` to keep it under its size cap."""

from __future__ import annotations

from datetime import date


def years(day: date, count: int) -> date:
    return day.replace(year=day.year + count, day=min(day.day, 28)) if (day.month, day.day) == (2, 29) else day.replace(year=day.year + count)


def nearest_year(first: tuple, end: date, a: date) -> tuple[tuple, date]:
    """"9 Nov to 14 Nov" said on 10 Nov: the first end a year back or the last a year on, whichever window sits nearest today (L-chat-327)."""
    back = ((years(first[0], -1), years(first[1], -1), first[2]), end)
    ahead = (first, years(end, 1))
    return min((back, ahead), key=lambda w: abs((w[0][0] + (w[1] - w[0][0]) / 2 - a).days))
