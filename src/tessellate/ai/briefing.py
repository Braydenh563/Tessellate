"""The scheduled morning briefing (L-general-749; owner idea 2026-11-11).

Two small parts: `due_slot` says whether a briefing is due (pure, on a clock
the caller passes), and `write_if_due` writes one into Chat when it is. The
rule the owner asked for: written once when due, never once per app open,
never twice after a restart, and a slot missed while the app was closed is
written once at the next start, not once per missed day.

How "once" holds: the newest slot already written is kept as the
`briefing_last_slot` preference, and it is saved BEFORE the chat is written
(a claim), so a second tick, a second window or a restart that follows sees it
done. A write that fails gives the claim back so the next tick tries again.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from tessellate.ai.reminder_private import reminder_texts
from tessellate.core import deps
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import Conversation, Entry, Reminder, utcnow
from tessellate.core.calendar_words import localised_days
from tessellate.entry import meeting_people

logger = logging.getLogger("tessellate.briefing")

FREQUENCIES = ("off", "daily", "weekdays", "weekly")
#: A weekly briefing is Monday's: the week's first one, whatever the first day shown in Statistics.
WEEKLY_DAY = 0
SLOT_FORMAT = "%Y-%m-%dT%H:%M"
#: Longest look back for "what changed" so a briefing after a long absence stays short.
MAX_LOOKBACK_DAYS = 8


def parse_time(value: object) -> time:
    """"08:30" as a time; 08:00 for anything else."""
    try:
        hours, minutes = str(value).split(":")
        return time(int(hours), int(minutes))
    except (ValueError, TypeError):
        return time(8, 0)


def _on_schedule(day: date, frequency: str) -> bool:
    if frequency == "daily":
        return True
    if frequency == "weekdays":
        return day.weekday() < 5
    return frequency == "weekly" and day.weekday() == WEEKLY_DAY


def latest_slot(now: datetime, frequency: str, at: time) -> datetime | None:
    """The newest scheduled moment at or before `now`, or None when off."""
    if frequency not in FREQUENCIES or frequency == "off":
        return None
    for back in range(8):
        day = now.date() - timedelta(days=back)
        slot = datetime.combine(day, at)
        if _on_schedule(day, frequency) and slot <= now:
            return slot
    return None


def due_slot(now: datetime, frequency: str, at: time, last: str) -> datetime | None:
    """The slot to write now, or None. Only the newest slot counts, so any
    number of missed days make one briefing."""
    slot = latest_slot(now, frequency, at)
    if slot is None:
        return None
    try:
        done = datetime.strptime(str(last), SLOT_FORMAT)
    except ValueError:
        done = None
    return slot if done is None or slot > done else None


def _changed(session, since: datetime, label: str) -> list[str]:  # noqa: ANN001
    """How many notes changed `since`, and the newest five by name; nothing when none did."""
    changed = session.scalars(
        #: Never a private note's name in a plain chat, nor a draft, a board or a map topic (as `activity_recent._touches`).
        select(Entry)
        .where(
            Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.is_draft.is_(False),
            Entry.is_board.is_(False), Entry.map_topic.is_(False), Entry.updated_at >= since,
        )
        .order_by(Entry.updated_at.desc())
        .limit(50)
    ).all()
    if not changed:
        return []
    #: The one name for a note, through the activity answers' reader (the composer boundary only shrinks).
    from tessellate.ai import activity

    names = [activity._note_name(e.content) for e in changed[:5]]  # noqa: SLF001
    more = f", and {len(changed) - 5} more" if len(changed) > 5 else ""
    return [f"**Notes changed {label}:** {len(changed)}", "- " + "; ".join(names) + more]


def _lines(session, slot: datetime, since: datetime, changed_label: str = "since the last briefing") -> list[str]:  # noqa: ANN001
    """The briefing's own lines: the day's meetings, what is due, what is overdue, what changed."""
    day_start = datetime.combine(slot.date(), time.min)
    from tessellate.ai import meetings_today

    every = meeting_people.every(session)
    meetings = meetings_today.among(every, slot.date())
    #: Stored as UTC, said on the user's clock. A meeting's own reminder is the meeting, today's row or a day gone by.
    open_ones = session.scalars(select(Reminder).where(Reminder.done.is_(False), Reminder.due_at.is_not(None)).order_by(Reminder.due_at))
    due = [(r, loaded_users_clock(r.due_at).replace(tzinfo=None)) for r in open_ones if not meetings_today.is_its_own(session, r, every)]
    texts = reminder_texts(session, [r for r, _ in due])
    today = [(r, at) for r, at in due if day_start <= at < day_start + timedelta(days=1)]
    overdue = [(r, at) for r, at in due if at < day_start]
    out = meetings_today.briefing(session, meetings, every)
    if today:
        out += ["**Due today**"] + [f"- {texts[r.id]} ({at:%H:%M})" for r, at in today]
    if overdue:
        out += ["**Overdue**"] + [f"- {texts[r.id]} ({localised_days(f'{at.day} {at:%B}')})" for r, at in overdue[:10]]
    out += _changed(session, since, changed_label)
    return out or ["Nothing is due and no notes changed."]


#: A bare request in Chat ("brief me", "give me a briefing", "my morning briefing", "daily brief"); "brief me on X" is a summary of X.
_ASKED = re.compile(
    r"^(?:(?:hey |ok |okay )?(?:please )?(?:can|could) you |please )?"
    r"(?:brief me(?: on (?:today|(?:my|the) day))?"
    r"|(?:give|show|write|do) me (?:a|my|the) (?:(?:quick|morning|daily) )*(?:briefing|brief)"
    r"|(?:(?:a|my|the) )?(?:(?:quick|morning|daily) )*briefing|(?:(?:a|my|the) )?(?:(?:quick|morning|daily) )+brief)"
    r"(?: please| now| today)?$"
)


def asked(message: str) -> bool:
    """Whether the whole message asks for the briefing and names no subject."""
    text = " ".join(re.sub(r"[^a-z ]", " ", str(message or "").lower()).split())
    return bool(_ASKED.match(text))


def on_request(session, now: datetime) -> str:  # noqa: ANN001
    """The briefing for `now`, as the chat's own answer: what is due and overdue, and the notes changed in the last day."""
    return compose(session, now, now - timedelta(days=1), "in the last day")[1]


def compose(session, slot: datetime, since: datetime, changed_label: str = "since the last briefing") -> tuple[str, str]:  # noqa: ANN001
    """(title, markdown body) of the briefing for `slot`."""
    #: The day by hand: `%-d` is not a strftime code on Windows. No "Good morning": the time is the person's choice.
    day = localised_days(f"{slot:%A} {slot.day} {slot:%B}")
    return f"Briefing, {day}", "\n".join([f"Here is {day}.", ""] + _lines(session, slot, since, changed_label))


def write_if_due(now: datetime, config=None, db=None) -> bool:  # noqa: ANN001
    """Write the briefing when one is due; True when it did. Never raises."""
    config = config or deps.get_config()
    frequency = str(config.get_preference("briefing_frequency", "off"))
    at = parse_time(config.get_preference("briefing_time", "08:00"))
    last = str(config.get_preference("briefing_last_slot", "") or "")
    slot = due_slot(now, frequency, at, last)
    if slot is None:
        return False
    if not last:
        #: Switched on after this morning's time: arm from here, so turning it on at three o'clock
        #: does not write a morning briefing at once; the next slot is the first one written.
        config.set_preference("briefing_last_slot", slot.strftime(SLOT_FORMAT))
        return False
    try:
        #: The claim: saved before the chat is written, given back if the write fails.
        config.set_preference("briefing_last_slot", slot.strftime(SLOT_FORMAT))
        previous = datetime.strptime(last, SLOT_FORMAT)
        #: Stored times are naive UTC; the look-back is how long it was since the last briefing, 1 to 8 days.
        back = min(max(now - previous, timedelta(days=1)), timedelta(days=MAX_LOOKBACK_DAYS))
        with (db or deps.get_db()).session() as session:
            title, body = compose(session, slot, utcnow().replace(tzinfo=None) - back)
            message = {"role": "assistant", "content": body, "thinking": None, "at": utcnow().isoformat()}
            session.add(Conversation(title=title, messages=json.dumps([message])))
            session.commit()
        return True
    except Exception:  # noqa: BLE001  # top of a worker thread: a locked notebook or a failed write waits for the next tick
        logger.warning("the scheduled briefing was not written", exc_info=True)
        config.set_preference("briefing_last_slot", last)
        return False


#: How often the loop looks at the clock; a slot is written within a minute of its time.
TICK_SECONDS = 60
_lock = threading.Lock()
_stop: threading.Event | None = None


def _loop(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            config = deps.get_config()
            write_if_due(config_now(config), config)
        except Exception:  # noqa: BLE001  # a tick that fails changes nothing but the next tick
            logger.debug("briefing tick failed", exc_info=True)
        stop.wait(TICK_SECONDS)


def config_now(config) -> datetime:  # noqa: ANN001
    """Now on the person's clock, naive, as the slots are."""
    from tessellate.core.config import user_now

    return user_now(config).replace(tzinfo=None)


def start() -> None:
    """Start the one-minute check. Idempotent."""
    global _stop
    with _lock:
        if _stop is not None and not _stop.is_set():
            return
        from tessellate.core import jobs

        stop = _stop = threading.Event()
        jobs.thread("briefing", lambda: _loop(stop), stop=stop.set)


def configure(config) -> None:  # noqa: ANN001
    """Run the check while a frequency is set, stop it when it is off."""
    if str(config.get_preference("briefing_frequency", "off")) == "off":
        stop()
    else:
        start()


def stop() -> None:
    """Ask the check to finish (shutdown and tests)."""
    global _stop
    with _lock:
        event, _stop = _stop, None
    if event is not None:
        event.set()
