"""A reminder that is a calendar event (TIMELINE_PLAN 12 rows 7 and 8): `kind`, an end, a place and people.

Kept apart from `routes_reminders` so that file's own size stays. The row is the reminders table's (decision 27: no
events table), so the bin, undo, notifications and the list all treat an event as they treat a reminder; this module
only validates the four added fields and says them back.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.repo import reminders as reminder_repo

Kind = Literal["reminder", "event"]
Place = Annotated[str, Field(max_length=200)]
People = Annotated[list[Annotated[str, Field(max_length=80)]], Field(max_length=20)]


class Fields(BaseModel):
    """What a create or an edit may carry for an event: `due_at` is its start; on an edit, null clears the end."""

    kind: Kind = "reminder"
    end_at: datetime | None = None
    place: Place | None = None
    people: People | None = None


def naive_utc(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo is not None else moment


def refuse(detail: str) -> None:
    raise HTTPException(status_code=422, detail=detail)


def check(kind: str, start: datetime, end: datetime | None, place: str | None, people: list[str] | None) -> None:
    """422 for an end before the start, or an end, place or people on a plain reminder."""
    if kind != "event" and (end is not None or place or people):
        refuse("An end, a place or people belong to an event: make it an event first.")
    if end is not None and naive_utc(end) < naive_utc(start):
        refuse("The event's end is before its start.")


def stored(kind: str, end: datetime | None, place: str | None, people: list[str] | None) -> dict:
    """The columns for a new event (or the plain defaults for a reminder)."""
    event = kind == "event"
    return {
        "kind": kind,
        "end_at": end if event else None,
        "place": (place or "").strip() or None if event else None,
        "people": reminder_repo.pack_people(people) if event else None,
    }


def has_ended(start: datetime, end: datetime | None, now: datetime) -> bool:
    """Whether an event is over by `now`: it has an end that is past, or no end and a start that is past."""
    return naive_utc(end or start) < naive_utc(now)


def fields(session: Session, reminder) -> dict:  # noqa: ANN001
    """What an event adds to a reminder's JSON: the kind, end, place and people with their entity links."""
    return {
        "kind": reminder.kind or "reminder",
        "end_at": reminder.end_at.isoformat() if reminder.end_at else None,
        "place": reminder.place or None,
        "people": reminder_repo.people_links(session, reminder.people),
    }


def feed_fields(session: Session, reminder) -> dict:  # noqa: ANN001
    """What a timeline row adds for a reminder: whether it is an event, and for one its end, the last day
    when that is not the start's (the calendar's multi-day span), place and people."""
    event = (reminder.kind or "reminder") == "event"
    end = reminder.end_at if event else None
    return {
        "event": event,
        "end_at": end.isoformat() if end else None,
        "until": end.date().isoformat() if end and end.date() > reminder.due_at.date() else None,
        "place": reminder.place or None,
        "people": reminder_repo.people_links(session, reminder.people) if event else [],
    }


def apply_update(reminder, sent: dict, *, start: datetime) -> None:  # noqa: ANN001
    """Apply an edit's event fields (only those the body named, so null clears the end)."""
    kind = sent.get("kind", reminder.kind or "reminder")
    end = sent["end_at"] if "end_at" in sent else reminder.end_at
    place = sent["place"] if "place" in sent else reminder.place
    people = sent["people"] if "people" in sent else reminder_repo.unpack_people(reminder.people)
    if kind != "event":
        # Turning an event back into a reminder drops what only an event has; naming them on a reminder is refused.
        if reminder.kind == "event" and "kind" in sent:
            end, place, people = None, None, None
        check(kind, start, end, place if "place" in sent else None, people if "people" in sent else None)
    else:
        check(kind, start, end, place, people)
    reminder.kind = kind
    reminder.end_at = end if kind == "event" else None
    reminder.place = (place or "").strip() or None if kind == "event" else None
    reminder.people = reminder_repo.pack_people(people) if kind == "event" else None
