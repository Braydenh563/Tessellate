"""The reminder a meeting has of itself: its title, due when it starts, said a little before.

An ordinary reminder on the meeting's note, so snoozing, the bell and a calendar export are what they always were. It is
marked as the meeting's own in `kind` (said to readers as a reminder, `reminder_events.said_kind`), so a snooze does not
part them, and it moves with the meeting when its title or time is changed in the note."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from tessellate.core import clock, config, deps
from tessellate.core.database import Entry, Reminder
from tessellate.core.session_events import on_session
from tessellate.entry import meeting_people, task_lines
from tessellate.entry import meetings as shape
from tessellate.entry.bin import including_binned
from tessellate.entry.reminder_events import MEETING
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


def _twin(reminder, named: tuple[str, datetime] | None) -> bool:  # noqa: ANN001
    """An unmarked reminder that says the meeting's title at its start (one brought in from a file)."""
    if named is None:
        return False
    title, starts = named
    return clock.naive_utc(reminder.due_at) == starts and task_lines.key(reminder.text or "") == task_lines.key(title)


def _of(rows: list, named: tuple[str, datetime] | None):  # noqa: ANN202
    """The meeting's own among a note's reminders: the marked one still open, or one ticked for the time it has now."""
    marked = [r for r in rows if r.kind == MEETING]
    if still := [r for r in marked if not r.done]:
        return max(still, key=lambda r: r.id)
    ticked = [r for r in marked if named and clock.naive_utc(r.due_at) >= named[1]]
    return next(iter(ticked), None) or next((r for r in rows if _twin(r, named)), None)


def of(session: Session, entry):  # noqa: ANN001, ANN201
    """The meeting's reminder of itself, or None."""
    return _of(reminder_repo.on_note(session, entry.id), _named(entry.content or ""))


def is_of(reminder, content: str) -> bool:  # noqa: ANN001
    """Whether a reminder on a meeting's note is the meeting's own."""
    return (reminder.kind == MEETING and shape.is_meeting(content)) or _twin(reminder, _named(content))


def make(session: Session, entry):  # noqa: ANN001, ANN201
    """The one it has, or a new one; None for a meeting with no time, or one that has begun."""
    named = _named(entry.content or "")
    if named is None or named[1] <= clock.naive_utc(config.user_now(deps.get_config())):
        return None
    if (there := _of(reminder_repo.on_note(session, entry.id), named)) is not None and not there.done:
        return there
    title, starts = named
    return reminder_repo.create(
        session, text=title, due_at=clock.aware_utc(starts), entry_id=entry.id, priority="normal", alert_minutes=BEFORE_MINUTES, kind=MEETING
    )


def follow(rows: list, before: str, after: str) -> set[int]:
    """The meeting's reminder given its new title and time; its id, or nothing."""
    was, now = _named(before), _named(after)
    reminder = _of(rows, was)
    if reminder is None or now is None or was == now or reminder.done:
        return set()
    #: Words given to it by hand stay; a new time is the meeting's, snoozed or not.
    if was is None or task_lines.key(reminder.text or "") == task_lines.key(was[0]):
        reminder.text = now[0]
    if was is None or now[1] != was[1]:
        reminder_repo.move(reminder, now[1])
    return {reminder.id}


def _rest(session: Session, entry: Entry) -> None:
    """The meeting's own reminder into the bin with its note, and back with it: only the one that went with it, by the
    time they share, so one binned by hand stays there."""
    moved = inspect(entry).attrs.deleted_at.history.deleted
    went = None if entry.is_deleted else next(iter(moved), None)
    if not entry.is_deleted and went is None:
        return
    with session.no_autoflush, including_binned(session):
        rows = list(session.scalars(select(Reminder).where(Reminder.entry_id == entry.id)))
    for reminder in rows:
        if not is_of(reminder, entry.content or ""):
            continue
        if entry.is_deleted and reminder.deleted_at is None:
            reminder.deleted_at = entry.deleted_at
        elif not entry.is_deleted and reminder.deleted_at == went:
            reminder.deleted_at = None


#: Every way a note goes to the bin or comes back (its own route, a tool, an undo, a sync) is a flush of `is_deleted`.
@on_session("before_flush")
def _rest_with_its_note(session, flush_context, instances) -> None:  # noqa: ANN001
    for entry in [row for row in session.dirty if isinstance(row, Entry)]:
        if inspect(entry).attrs.is_deleted.history.has_changes():
            _rest(session, entry)


def about(session: Session, reminder) -> str:  # noqa: ANN001
    """The words a reminder's brief looks for people in: its own, and for a meeting's, those of everybody coming."""
    return ", ".join([reminder.text, *coming(session, reminder)])


def coming(session: Session, reminder) -> list[str]:  # noqa: ANN001
    """Everybody coming to the meeting a reminder is of, as written; nobody for any other reminder."""
    entry = reminder.entry_id and reminder_repo.its_note(session, reminder)
    if not entry or entry.is_private or not is_of(reminder, entry.content or ""):
        return []
    return shape.attendees(entry.content or "")
