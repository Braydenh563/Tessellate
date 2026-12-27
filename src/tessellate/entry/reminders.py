"""A reminder's own acts: done, change, restore, and the rules on a due time. The routes (`api/routes_reminders`), the chat acts and the desktop notifier call these."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import AfterValidator, Field, field_validator
from sqlalchemy.orm import Session

from tessellate.ai import adapt_answers_use, recognise_reminders, reminder_detail
from tessellate.core import clock, deps
from tessellate.core.database import Entry, utcnow
from tessellate.entry import reminder_events
from tessellate.entry.bin import including_binned
from tessellate.entry.reminder_detail_schemas import DetailEdit
from tessellate.entry.schemas import not_blank
from tessellate.repo import content as content_repo
from tessellate.repo import reminders as reminder_repo

Priority = Literal["low", "normal", "high"]
def _falls(rule: str) -> str:
    if rule.startswith("FREQ=") and not recognise_reminders.keeps(rule):
        raise ValueError("That repeat has no day to fall on.")
    return rule


#: The three words, or a rule the reader keeps as itself (every weekday,
#: every 2 weeks, the last Friday of the month: TIMELINE_PLAN 11 row 8).
Recurring = Annotated[
    str,
    Field(max_length=130, pattern=r"^(?:none|daily|weekly|monthly|" + recognise_reminders.STORED_RULE.pattern + r")$"),
    AfterValidator(_falls),
]


class ReminderUpdate(DetailEdit):
    text: str | None = Field(default=None, min_length=1, max_length=500)
    due_at: datetime | None = None
    done: bool | None = None
    priority: Priority | None = None
    recurring: Recurring | None = None
    #: 0 clears the alert (None leaves it as it is).
    alert_minutes: int | None = Field(default=None, ge=0, le=43200)
    #: Undo's door for a snooze (WORLD_CLASS_PLAN row 32): the time it goes
    #: back to is the old one, which is usually already past (an overdue
    #: reminder is what gets snoozed), so the past-date rule must not refuse it.
    restore: bool = False
    #: The note it is about: a task moved to another note takes its reminder
    #: with it (`/note-tasks/{id}/to-note`), and Undo and Redo put it back.
    entry_id: int | None = None
    #: A snooze, so the hour it was put off teaches the suggested times (L-chat-2238).
    snoozed: bool = False

    @field_validator("text")
    @classmethod
    def _text_is_not_blank(cls, text: str | None) -> str | None:
        return not_blank(text, "reminder")


def reject_if_off_the_calendar(due_at: datetime | None) -> None:
    """Refuse a due time whose UTC instant is past year 9999, before the store fails on it."""
    if due_at is None or due_at.tzinfo is None:
        return
    try:
        due_at.astimezone(timezone.utc)
    except OverflowError as exc:
        raise HTTPException(
            status_code=422, detail="That date is past the end of the calendar. Pick an earlier one."
        ) from exc


def reject_if_in_the_past(due_at: datetime) -> None:
    """A reminder due before now will never usefully fire, it's either an
    accidental past date (a slipped year, an AM/PM mix-up in the picker) or
    a "reminder" that isn't reminding of anything upcoming. A minute of
    slack covers submit latency and clock skew, not a real mistake.
    """
    now = utcnow()  # the module's one clock, so a test fixes both checks at once
    compare_at = clock.aware_utc(due_at)
    if compare_at < now - timedelta(minutes=1):
        raise HTTPException(
            status_code=422,
            detail="That reminder's due time is in the past. Pick a time that hasn't happened yet.",
        )


def writable(session: Session, reminder_id: int):  # noqa: ANN202
    """A write's row: 404 for none, 409 for one in the bin (`repo/content`)."""
    return content_repo.REMINDERS.writable(session, reminder_id)


def tick_its_task(session: Session, reminder) -> None:
    """A reminder done or opened again takes the job it is for with it: its task, its promise, its plan
    (L-general-992, L-general-8403)."""
    from tessellate.ai import one_tick

    one_tick.of_reminder(session, reminder)


def complete(session: Session, reminder, tz_offset_minutes: int) -> None:
    """Done, or for a repeating reminder its next time, and the task it names ticked. A next time in year
    10000 is refused and the reminder left as it was. `reminder` is a `writable` row."""
    try:
        reminder_repo.complete(session, reminder, tz_offset_minutes)
    except (ValueError, OverflowError) as exc:
        session.rollback()
        raise HTTPException(
            status_code=422, detail="The next time is past the end of the calendar. Pick an earlier one."
        ) from exc
    session.commit()
    adapt_answers_use.acted(session, reminder.entry_id, "done", tz_offset_minutes)
    if reminder.done:
        tick_its_task(session, reminder)


def _move_start(reminder, body: ReminderUpdate) -> None:
    """A new start. Its own time handed back (the edit form's minute) changes nothing, so a
    rule's chosen day (`repeat_day`) and its seconds stay."""
    if body.due_at is None or not (body.restore or not reminder_events.is_its_own_time(body.due_at, reminder.due_at)):
        return
    if not body.restore and "event" not in (body.kind, reminder.kind):
        reject_if_in_the_past(body.due_at)
    if clock.naive_utc(body.due_at) != clock.naive_utc(reminder.due_at):
        reminder.repeat_day = None
    reminder_repo.move(reminder, body.due_at)


def update(session: Session, reminder_id: int, body: ReminderUpdate, tz_offset_minutes: int = 0):  # noqa: ANN201
    """Change what was sent and nothing else; a done that changed ticks the task it names."""
    reminder = writable(session, reminder_id)
    if body.text is not None:
        reminder.text = body.text
    if body.entry_id is not None:
        deps.get_or_404(session, Entry, body.entry_id, "That note could not be found.")
        reminder.entry_id, reminder.document_id = body.entry_id, None
    reject_if_off_the_calendar(body.due_at)
    _move_start(reminder, body)
    sent = {name: getattr(body, name) for name in ("kind", "end_at") if name in body.model_fields_set}
    if sent or (body.due_at is not None and reminder.kind == "event"):
        reminder_events.apply_update(reminder, sent, start=reminder.due_at)
    if body.priority is not None:
        reminder.priority = body.priority
    if body.recurring is not None:
        if body.recurring != reminder.recurring:
            reminder.repeat_day = reminder.skip_dates = None
        reminder.recurring = body.recurring
    if body.alert_minutes is not None:
        reminder.alert_minutes = body.alert_minutes or None
    for field, value in reminder_detail.stored_edit(body.model_dump(exclude_unset=True)).items():
        setattr(reminder, field, value)
    was_done = reminder.done
    reminder_events.apply_done(session, reminder, body.done, tz_offset_minutes, body.snoozed)
    session.commit()
    if reminder.done != was_done:
        tick_its_task(session, reminder)
    return reminder


def restore(session: Session, reminder_id: int):  # noqa: ANN201
    """Back from the bin with its id and its target."""
    reminder, _was_binned = content_repo.restore(session, "reminder", reminder_id)
    #: Brought back alone while its note stays in the bin, it lets go of that note (L-general-10808).
    with including_binned(session):
        note = session.get(Entry, reminder.entry_id) if reminder.entry_id else None
    if note is not None and note.deleted_at is not None:
        reminder.entry_id = None
    session.commit()
    return reminder
