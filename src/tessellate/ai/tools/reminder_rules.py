"""The rules a new reminder is held to: its time read against the person's clock,
and the same words at the same minute being one reminder, not two (audit 1028 E29)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.realise import say_day
from tessellate.ai import reminder_parser
from tessellate.ai import when as when_words
from tessellate.ai.recognise_reminders import asked, kept_repeat, on_its_repeat, repeat_in, stored_repeat
from tessellate.ai.task_times import own_wall
from tessellate.ai.tools._common import ToolError
from tessellate.core.database import Reminder


def _minute(when: datetime | None) -> datetime | None:
    return when.replace(second=0, microsecond=0, tzinfo=None) if when else None


def _open_reminders(session: Session, text: str) -> list[Reminder]:
    """The reminders still waiting that say `text` (case and spacing aside)."""
    wanted = " ".join(text.split()).casefold()
    rows = session.scalars(select(Reminder).where(Reminder.done.is_(False), Reminder.deleted_at.is_(None))).all()
    return [r for r in rows if " ".join((r.text or "").split()).casefold() == wanted]


def held_reminder(session: Session, text: str, due_at: datetime) -> dict | None:
    """The result for a waiting reminder with these words at this minute, marked
    `existing`, else None."""
    for held in _open_reminders(session, text):
        if _minute(held.due_at) == _minute(due_at):
            own = own_wall(held.due_at)
            return {
                "id": held.id, "text": held.text, "due_at": held.due_at.isoformat(), "existing": True,
                "due": own.strftime("%A %d %B %Y, %H:%M"),
                "label": f"⏰ Already set for {own.strftime('%a %d %b %Y %H:%M')}",
            }
    return None


#: A `recurring` that says there is none.
_ONCE = frozenset({"", "none", "no", "never", "once", "null", "false"})


def _asked_repeat(said: str, now: datetime) -> str:
    """The rule a `recurring` argument asks for, in the store's words or the user's ("every weekday"), or "none". One
    the store cannot keep is refused: saved as "none" it was a reminder that never came back, and nobody told."""
    if said.lower() in _ONCE:
        return "none"
    if (kept := kept_repeat(said)) != "none":
        return kept
    as_rule = said.upper().removeprefix("RRULE:")
    rule = stored_repeat(as_rule) if as_rule.startswith("FREQ=") else repeat_in(said, now)
    if rule is None:
        raise ToolError(
            f"A reminder cannot repeat '{said}'. Give daily, weekly, monthly, a rule like FREQ=WEEKLY;BYDAY=MO,WE "
            "(FREQ, INTERVAL, BYDAY, BYMONTHDAY, UNTIL), or the user's words ('every friday except public holidays'), "
            "or ask the user how often."
        )
    return rule


def _said_time(said: str, now: datetime) -> tuple[datetime | None, str]:
    """When the user's words say it is due and how it repeats, by the reader every other surface uses; what that reader
    would ask is the refusal."""
    parsed = reminder_parser.parse_relative(said, now) or asked(when_words.parse_reminder_text(said, now))
    if parsed is None:
        return when_words.resolve(said, now), "none"
    if parsed.get("ask"):
        raise ToolError(f"{parsed['ask']} Ask the user, then call again with their answer in `when`.")
    return parsed["due_at"], parsed.get("recurring") or "none"


def when_and_repeat(args: dict, now: datetime) -> tuple[datetime, str]:
    """When a reminder is first due and how it repeats, read against `now`, or a ToolError saying what to give. The
    first due is a day the repeat falls on, whichever argument said which."""
    said = str(args.get("when") or "").strip()
    exact = str(args.get("due_at") or "").strip()
    due_at, repeat = _said_time(said, now) if said else (None, "none")
    if due_at is None and exact:
        due_at = when_words.resolve(exact, now)
    if due_at is None:
        raise ToolError(
            f"Couldn't read '{said or exact}' as a time. Put the user's own "
            "words in `when`, like 'tomorrow at 9am', 'in 20 minutes' or "
            "'Friday evening'."
            if said or exact
            else "Say when in `when`, in the user's words, like 'tomorrow at 9am'."
        )
    if due_at < now - timedelta(minutes=1):
        raise ToolError(
            f"{say_day(due_at, now.date())}, {due_at:%H:%M} has already passed. Ask the "
            "user for a time that has not happened yet."
        )
    #: The user's own words win over the model's summary of them ("every monday and thursday", and `recurring` weekly).
    repeat = repeat if repeat != "none" else _asked_repeat(str(args.get("recurring") or "").strip(), now)
    return on_its_repeat(repeat, due_at), repeat
