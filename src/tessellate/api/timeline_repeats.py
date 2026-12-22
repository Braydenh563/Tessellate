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
    """`placer` is the feed's own `_place_reminders`."""

    def place(found: list) -> list[dict]:
        placed: list[dict] = []
        placer(session, found, placed, scale, timeline_repo.space_names(session))
        return placed

    if since is None or until is None:
        return []
    zone = reminder_repo.their_zone(tz)
    window = tuple(event_times.wall(clock.naive_utc(at), zone) for at in (since, until))
    now = event_times.wall(utcnow(), zone)
    out = place(reminder_repo.running_into(session, clock.naive_utc(since)))
    for reminder in reminder_repo.repeating_before(session, clock.naive_utc(until)):
        start, end = event_times.wall(reminder.due_at, zone), event_times.wall(reminder.end_at, zone)
        times = event_times.coming(reminder.recurring, start, end, window, now, reminder.repeat_day)
        row = place([reminder])[0] if times else {}
        for at, till in times:
            last = event_times.last_day(at, till)
            out.append({**row, "key": f"{row['key']}@{at.date()}", "repeat": True, "at": _said(at, zone), "end_at": _said(till, zone),
                        "bucket": at.date().isoformat(), "until": last.isoformat() if last > at.date() else None})
    for row in out:
        row.pop("_at", None)
    return out


def _said(at: datetime | None, zone) -> str | None:  # noqa: ANN001
    return event_times.stored(at, zone).replace(tzinfo=timezone.utc).isoformat() if at else None
