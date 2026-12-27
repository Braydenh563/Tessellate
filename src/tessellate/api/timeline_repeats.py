"""What the calendar draws that no row is stored for (L-general-4711): the coming days of a repeating reminder, and an
event that began before the window and is still on in it. The rows are the feed's own, moved to their day; `repeat`
marks a coming day, which the calendar draws faint and opens as the reminder itself."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from tessellate.ai import event_times
from tessellate.core import clock
from tessellate.core.database import utcnow
from tessellate.repo import reminders as reminder_repo
from tessellate.repo import timeline as timeline_repo


def rows(session: Session, scale: str, placer: Callable, since: datetime | None, until: datetime | None, tz: int) -> list[dict]:
    """`placer` is the feed's own `_place_reminders`, called once for them all: it reads the spaces' names once too."""
    if since is None or until is None:
        return []
    begin, end = clock.naive_utc(since), clock.naive_utc(until)
    found = reminder_repo.beyond_window(session, begin, end)
    if not found:
        return []
    placed: list[dict] = []
    placer(session, found, placed, scale, timeline_repo.space_names(session))
    for row in placed:
        row.pop("_at", None)
    zone = reminder_repo.their_zone(tz)
    window, now = (event_times.wall(begin, zone), event_times.wall(end, zone)), event_times.wall(utcnow(), zone)
    out = [row for reminder, row in zip(found, placed) if reminder_repo.runs_into(reminder, begin)]
    for reminder, row in zip(found, placed):
        if reminder_repo.repeats_before(reminder, end):
            out.extend(_days(reminder, row, window, now, zone))
    return out


def _days(reminder, row: dict, window: tuple, now: datetime, zone) -> list[dict]:  # noqa: ANN001
    """`row` on each coming day of its reminder in the window."""
    start, end = event_times.wall(reminder.due_at, zone), event_times.wall(reminder.end_at, zone)
    out = []
    skips = event_times.skipped(reminder.skip_dates)
    for at, till in event_times.coming_on(reminder.repeat_zone, zone, reminder.recurring, start, end, window, now, reminder.repeat_day, skips):
        last = event_times.last_day(at, till)
        out.append({**row, "key": f"{row['key']}@{at.date()}", "repeat": True, "at": _said(at, zone), "end_at": _said(till, zone),
                    "bucket": at.date().isoformat(), "until": last.isoformat() if last > at.date() else None})
    return out


def _said(at: datetime | None, zone) -> str | None:  # noqa: ANN001
    return event_times.stored(at, zone).replace(tzinfo=timezone.utc).isoformat() if at else None
