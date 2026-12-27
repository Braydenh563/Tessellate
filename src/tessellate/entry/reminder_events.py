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
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import Entry, Reminder, impersonate_workspace
from tessellate.entry.bin import including_binned
from tessellate.ai import event_times, adapt_answers_use, reminder_detail
from tessellate.entry.manager import log_action
from tessellate.repo import reminders as reminder_repo


#: `Reminder.kind` of the one a meeting has of itself (`entry/meeting_reminder.py`). A mark, not a third kind of thing:
#: every reader is told "reminder".
MEETING = "meeting"


def said_kind(reminder) -> str:  # noqa: ANN001
    kind = reminder.kind or "reminder"
    return "reminder" if kind == MEETING else kind


def is_its_own_time(new: datetime, current: datetime) -> bool:
    """The time a reminder already has, as the edit form hands it back: its
    datetime field is cut to the minute, so "unchanged" is the same minute.
    An overdue reminder saved with its own past time is not a new past date
    (INBOX 1468: it was refused, so no overdue reminder could be edited)."""
    return abs(clock.naive_utc(new) - clock.naive_utc(current)) < timedelta(minutes=1)


def check(kind: str | None, start: datetime, end: datetime | None) -> None:
    """422 for an end before the start, or an end on a plain reminder."""
    if kind != "event" and end is not None:
        raise HTTPException(status_code=422, detail="An end belongs to an event: make it an event first.")
    if end is not None and clock.naive_utc(end) < clock.naive_utc(start):
        raise HTTPException(status_code=422, detail="The event's end is before its start.")


def stored(kind: str, end: datetime | None) -> dict:
    """The columns for a new event (or the plain defaults for a reminder)."""
    return {"kind": kind, "end_at": end if kind == "event" else None}


def has_ended(start: datetime, end: datetime | None, now: datetime) -> bool:
    """Whether an event is over by `now`: it has an end that is past, or no end and a start that is past."""
    return clock.naive_utc(end or start) < clock.naive_utc(now)


def fields(reminder) -> dict:  # noqa: ANN001
    """What an event adds to a reminder's JSON: the kind and the end."""
    return {"kind": said_kind(reminder), "end_at": reminder.end_at.isoformat() if reminder.end_at else None}


def feed_fields(session: Session, reminder) -> dict:  # noqa: ANN001
    """What a timeline row adds for a reminder: whether it is an event, and for one its end, the last day
    when that is not the start's (the calendar's multi-day span), place and people with the entity page each
    names (found now from the name, never stored)."""
    event = (reminder.kind or "reminder") == "event"
    end = reminder.end_at if event else None
    first, till = loaded_users_clock(reminder.due_at).replace(tzinfo=None), loaded_users_clock(end).replace(tzinfo=None) if end else None
    last = event_times.last_day(first, till)
    return {
        "event": event,
        "end_at": end.isoformat() if end else None,
        "until": last.isoformat() if last > first.date() else None,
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
    if not (kind == "reminder" and reminder.kind == MEETING):
        reminder.kind = kind
    reminder.end_at = end if kind == "event" else None


def apply_done(session, reminder, done: bool | None, tz_offset_minutes: int, snoozed: bool = False) -> None:  # noqa: ANN001
    """`done` from a PUT. Done on a repeating reminder rolls it to its next time, as `/complete` does (L-general-664).
    A snooze or a tick also teaches the suggested reminder times (L-chat-2238)."""
    if snoozed:
        adapt_answers_use.acted(session, reminder.entry_id, "snooze", tz_offset_minutes)
    elif done and not reminder.done:
        adapt_answers_use.acted(session, reminder.entry_id, "done", tz_offset_minutes)
    if done and not reminder.done and reminder.recurring not in (None, "none"):
        reminder_repo.complete(session, reminder, tz_offset_minutes)
    elif done is not None and done != reminder.done:
        reminder.done = done
        log_action(session, "edited", "reminder", reminder.id, "done" if done else "reopened")
    elif session.is_modified(reminder):  # when it was changed is what a sync goes by (`entry/sync_rows.py`)
        log_action(session, "edited", "reminder", reminder.id, "snoozed" if snoozed else "changed")


def same_instant(text: str, stored: datetime) -> bool:
    """Whether the sent time is the stored due time; an unreadable one is not (409, not a guess)."""
    try:
        sent = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return False
    utc = lambda d: clock.aware_utc(d).astimezone(timezone.utc)  # noqa: E731
    return utc(sent) == utc(stored)


def rest_with_note(session: Session, entry: Entry) -> None:
    """The note's reminders still to come (and its meeting's own) into the bin with it, and back with it: only those that
    went with it, by the time they share, so one binned by hand stays there. A done one stays done."""
    went = None if entry.is_deleted else next(iter(inspect(entry).attrs.deleted_at.history.deleted), None)
    if not entry.is_deleted and went is None:
        return
    for row in reminder_repo.on_note_with_binned(session, entry.id):
        if entry.is_deleted and row.deleted_at is None and (not row.done or row.kind == MEETING):
            row.deleted_at = entry.deleted_at
        elif not entry.is_deleted and row.deleted_at == went:
            row.deleted_at = None


def rest_binned(session: Session) -> int:
    """A note binned before its reminders went with it keeps them due: put right at a start, at the note's own time
    there, so restoring the note brings them back. How many went."""
    went = 0
    with impersonate_workspace(session, "all"), including_binned(session):
        stale = (
            select(Reminder, Entry.deleted_at).join(Entry, Entry.id == Reminder.entry_id)
            .where(Entry.is_deleted, Entry.deleted_at.is_not(None), Reminder.deleted_at.is_(None), Reminder.done.is_(False) | (Reminder.kind == MEETING))
        )
        for row, at in session.execute(stale).all():
            row.deleted_at, went = at, went + 1
        session.commit()
    return went
