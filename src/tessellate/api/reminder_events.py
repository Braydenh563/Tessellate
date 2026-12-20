"""A reminder that is a calendar event (TIMELINE_PLAN 12 rows 7 and 8): `kind` and an end.

Kept apart from `routes_reminders` so that file's own size stays. The row is the reminders table's (decision 27: no
events table), so the bin, undo, notifications and the list all treat an event as they treat a reminder; this module
only validates the two added fields and says them back. The place and people are the reminder detail's
(`location`, `people`: L-general-750, 751), on a plain reminder as on an event; the request fields are
`reminder_detail_schemas`'s.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.ai import reminder_detail
from tessellate.repo import reminders as reminder_repo


def naive_utc(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo is not None else moment


def is_its_own_time(new: datetime, current: datetime) -> bool:
    """The time a reminder already has, as the edit form hands it back: its
    datetime field is cut to the minute, so "unchanged" is the same minute.
    An overdue reminder saved with its own past time is not a new past date
    (INBOX 1468: it was refused, so no overdue reminder could be edited)."""
    return abs(naive_utc(new) - naive_utc(current)) < timedelta(minutes=1)


def refuse(detail: str) -> None:
    raise HTTPException(status_code=422, detail=detail)


def check(kind: str | None, start: datetime, end: datetime | None) -> None:
    """422 for an end before the start, or an end on a plain reminder."""
    if kind != "event" and end is not None:
        refuse("An end belongs to an event: make it an event first.")
    if end is not None and naive_utc(end) < naive_utc(start):
        refuse("The event's end is before its start.")


def stored(kind: str, end: datetime | None) -> dict:
    """The columns for a new event (or the plain defaults for a reminder)."""
    return {"kind": kind, "end_at": end if kind == "event" else None}


def has_ended(start: datetime, end: datetime | None, now: datetime) -> bool:
    """Whether an event is over by `now`: it has an end that is past, or no end and a start that is past."""
    return naive_utc(end or start) < naive_utc(now)


def fields(reminder) -> dict:  # noqa: ANN001
    """What an event adds to a reminder's JSON: the kind and the end."""
    return {"kind": reminder.kind or "reminder", "end_at": reminder.end_at.isoformat() if reminder.end_at else None}


def feed_fields(session: Session, reminder) -> dict:  # noqa: ANN001
    """What a timeline row adds for a reminder: whether it is an event, and for one its end, the last day
    when that is not the start's (the calendar's multi-day span), place and people with the entity page each
    names (found now from the name, never stored)."""
    event = (reminder.kind or "reminder") == "event"
    end = reminder.end_at if event else None
    return {
        "event": event,
        "end_at": end.isoformat() if end else None,
        "until": end.date().isoformat() if end and end.date() > reminder.due_at.date() else None,
        "location": reminder.location or None,
        "people": reminder_repo.people_links(session, reminder_detail.people_out(reminder.people)) if event else [],
    }


def apply_update(reminder, sent: dict, *, start: datetime) -> None:  # noqa: ANN001
    """Apply an edit's event fields (only those the body named, so null clears the end)."""
    kind = sent.get("kind") or reminder.kind or "reminder"
    end = sent["end_at"] if "end_at" in sent else reminder.end_at
    if kind != "event":
        # Turning an event back into a reminder drops its end; naming one on a reminder is refused.
        if reminder.kind == "event" and sent.get("kind"):
            end = None
        check(kind, start, end if "end_at" in sent and sent["end_at"] is not None else None)
    else:
        check(kind, start, end)
    reminder.kind = kind
    reminder.end_at = end if kind == "event" else None
