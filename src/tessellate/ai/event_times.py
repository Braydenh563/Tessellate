"""An event's times as one thing: its length kept when it moves, whether it covers whole days, the last day it is
on, and the coming times of a repeat (L-general-4711, 4715, 4723, 4724). Wall clocks in the person's zone, no zone
attached, unless a name says otherwise; nothing here reads a clock or the store."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta

from tessellate.ai import recognise_reminders
from tessellate.core import clock, ics_zones

#: How a whole day ends in the store: the last minute of the event's last day.
DAY_ENDS = time(23, 59)
#: When a whole-day event rings: the start of its day is midnight, which wakes people.
RINGS_AT = time(9)
#: How many times one repeat may be drawn in a window; the widest the app asks for is a year of days.
MOST = 400


def wall(at: datetime | None, zone) -> datetime | None:  # noqa: ANN001
    """A stored moment (UTC, no zone) as the clock on the wall in `zone`."""
    return clock.aware_utc(at).astimezone(zone).replace(tzinfo=None) if at else None


def stored(at: datetime | None, zone) -> datetime | None:  # noqa: ANN001
    """A wall clock in `zone` as the store keeps it."""
    return clock.naive_utc(at.replace(tzinfo=zone)) if at else None


def moved_end(start: datetime, end: datetime | None, to: datetime, zone) -> datetime | None:  # noqa: ANN001
    """The stored end of an event moved from `start` to `to`: as long as it was on the wall clock, so "9 to 12" is
    three hours on the day the clocks change too."""
    if end is None:
        return None
    return stored(wall(end, zone) + (wall(to, zone) - wall(start, zone)), zone)


def whole_day(start: datetime, end: datetime | None) -> bool:
    """Whether an event covers whole days: midnight to the last minute of its last day (or that day's midnight)."""
    return end is not None and start.time() == time() and end >= start and end.replace(second=0, microsecond=0).time() in (time(), DAY_ENDS)


def last_day(start: datetime, end: datetime | None) -> date:
    """The last day an event is on. One that ends at midnight was over the evening before."""
    if end is None or end <= start:
        return start.date()
    if end.time() == time() and not whole_day(start, end):
        return end.date() - timedelta(days=1)
    return end.date()


def rings(start: datetime, end: datetime | None) -> datetime:
    """When an event says it is on: its start, or nine in the morning of a whole day."""
    return datetime.combine(start.date(), RINGS_AT) if whole_day(start, end) else start


def skipped(kept: str | None) -> dict[date, str]:
    """A repeat's left-out days (`Reminder.skip_dates`, a JSON list), the person's own days: each with "" or, when its
    time was moved rather than dropped, the moment it moved to (`20260825T190000Z`). Anything else in it is not one."""
    out: dict[date, str] = {}
    try:
        items = json.loads(kept or "[]")
    except ValueError:
        return out
    for item in items if isinstance(items, list) else []:
        day, _, moved = str(item).partition(">")
        try:
            out[date.fromisoformat(day)] = moved[:16]
        except ValueError:
            continue
    return out


def kept_skips(days: dict[date, str]) -> str | None:
    """`skipped` back as the column holds it; None for none."""
    return json.dumps([f"{day.isoformat()}>{moved}" if moved else day.isoformat() for day, moved in sorted(days.items())]) if days else None


def following(rule: str, at: datetime, anchor: int | None, skips) -> datetime:  # noqa: ANN001
    """The next time of a repeat after `at` that is not on a left-out day."""
    for _ in range(len(skips) + 1):
        at = recognise_reminders.next_occurrence(rule, at, anchor)
        if at.date() not in skips:
            break
    return at


def coming(rule: str, start: datetime, end: datetime | None, window: tuple[datetime, datetime], now: datetime, anchor: int | None = None, skips=()) -> list[tuple[datetime, datetime | None]]:  # noqa: ANN001, E501
    """The times a repeat falls on in the window after its own next one, each as long as the first. One already gone by
    `now` is left out: finishing the repeat rolls it past those (`repo.reminders.complete`)."""
    if not rule or rule == "none":
        return []
    long = end - start if end else timedelta()
    out, at, day = [], start, anchor or start.day
    for _ in range(20 * MOST):
        at = recognise_reminders.next_occurrence(rule, at, day)
        if at > window[1] or len(out) >= MOST or recognise_reminders.past_end(rule, at.date()):
            break
        if at > now and at + long >= window[0] and at.date() not in skips:
            out.append((at, at + long if end else None))
    return out


def across(at: datetime | None, clock_from, clock_to) -> datetime | None:  # noqa: ANN001
    """A wall clock in one zone as the wall clock in another."""
    return at.replace(tzinfo=clock_from).astimezone(clock_to).replace(tzinfo=None) if at else None


def coming_on(kept: str | None, mine, rule: str, start: datetime, end: datetime | None, window: tuple[datetime, datetime], now: datetime,  # noqa: ANN001
              anchor: int | None = None, skips=()) -> list[tuple[datetime, datetime | None]]:  # noqa: ANN001
    """`coming`, with every clock the person's (`mine`), for a repeat that may keep another zone (`Reminder.repeat_zone`):
    it is stepped on that zone's clock, its left-out days and last day are that zone's."""
    zone = ics_zones.series_zone(kept, mine)
    if zone is mine:
        return coming(rule, start, end, window, now, anchor, skips)
    first, till, since, until, at = (across(one, mine, zone) for one in (start, end, *window, now))
    return [(across(a, zone, mine), across(b, zone, mine)) for a, b in coming(rule, first, till, (since, until), at, anchor, skips)]
