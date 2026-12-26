"""The reminder a meeting has of itself: its title, due when it starts, said a little before.

An ordinary reminder on the meeting's note, so snoozing, the bell and a calendar export are what they always were. It is
known by its words and its time, the meeting's own, and moves with them when either is changed in the note."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.core import clock, config, deps
from tessellate.entry import meeting_people, task_lines
from tessellate.entry import meetings as shape
from tessellate.repo import reminders as reminder_repo

#: How long before it starts it is said.
BEFORE_MINUTES = 10


def _named(content: str) -> tuple[str, datetime] | None:
    """What a meeting's own reminder is called and when it is due (UTC, no zone); None with no time to be due at."""
    if not shape.is_meeting(content) or ":" not in shape.meeting_date(content):
        return None
    title, starts = meeting_people.title_of(content), shape.starts(shape.meeting_date(content))
    if not title or starts is None:
        return None
    zone = config.user_now(deps.get_config()).tzinfo
    return title, clock.naive_utc(starts.replace(tzinfo=zone))


def _of(rows: list, named: tuple[str, datetime] | None):  # noqa: ANN202
    if named is None:
        return None
    title, starts = named
    return next((r for r in rows if clock.naive_utc(r.due_at) == starts and task_lines.key(r.text or "") == task_lines.key(title)), None)


def of(session: Session, entry):  # noqa: ANN001, ANN201
    """The meeting's reminder of itself, or None."""
    return _of(reminder_repo.on_note(session, entry.id), _named(entry.content or ""))


def is_of(reminder, content: str) -> bool:  # noqa: ANN001
    """Whether a reminder on a meeting's note is the meeting's own."""
    return _of([reminder], _named(content)) is not None


def make(session: Session, entry):  # noqa: ANN001, ANN201
    """The one it has, or a new one; None for a meeting with no time, or one that has begun."""
    named = _named(entry.content or "")
    if named is None or named[1] <= clock.naive_utc(config.user_now(deps.get_config())):
        return None
    if (there := _of(reminder_repo.on_note(session, entry.id), named)) is not None and not there.done:
        return there
    title, starts = named
    return reminder_repo.create(
        session, text=title, due_at=clock.aware_utc(starts), entry_id=entry.id, priority="normal", alert_minutes=BEFORE_MINUTES
    )


def follow(rows: list, before: str, after: str) -> set[int]:
    """The meeting's reminder given its new title and time; its id, or nothing."""
    was, now = _named(before), _named(after)
    reminder = _of(rows, was)
    if reminder is None or now is None or was == now or reminder.done:
        return set()
    reminder.text = now[0]
    if now[1] != was[1]:
        reminder_repo.move(reminder, now[1])
    return {reminder.id}


def about(session: Session, reminder) -> str:  # noqa: ANN001
    """The words a reminder's brief looks for people in: its own, and for a meeting's, those of everybody coming."""
    entry = reminder.entry_id and reminder_repo.its_note(session, reminder)
    if not entry or entry.is_private or not is_of(reminder, entry.content or ""):
        return reminder.text
    return ", ".join([reminder.text, *shape.attendees(entry.content or "")])
