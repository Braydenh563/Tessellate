"""Calendar events for the chat agent (TIMELINE_PLAN 12 rows 7 and 8): `add_event` and `list_events`.

An event is a reminder row with `kind` "event" (decision 27), so the writer is `_set_reminder`'s: the time is read from
the user's words by the app, and the same words at the same minute are one event. Unlike a reminder, an event may
already have happened (logging a call you had), and is then stored done.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import reminder_detail, reminder_private
from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.ai.tools.reminder_rules import held_reminder
from tessellate.core import deps
from tessellate.core.database import Reminder
from tessellate.entry import manager

_NAMES = {"type": "array", "items": {"type": "string"}}


def _said(words: str, reference):  # noqa: ANN001, ANN202
    from tessellate.ai import when as when_words

    return when_words.resolve(words.strip(), reference) if words.strip() else None


def _span(args: dict, now) -> tuple:
    said = str(args.get("when") or args.get("due_at") or "").strip()
    start = _said(str(args.get("when") or ""), now) or _said(str(args.get("due_at") or ""), now)
    if start is None:
        raise ToolError(f"Couldn't read '{said}' as a start. Put the user's words in `when`, like 'yesterday at 2pm'." if said else "Say when it starts in `when`.")
    end_words = str(args.get("end") or args.get("end_at") or "")
    #: An end said as a time alone ("until 3pm") belongs to the start's day: read against the start.
    end = _said(end_words, start) if end_words.strip() else None
    if end_words.strip() and end is None:
        raise ToolError(f"Couldn't read '{end_words}' as an end. Leave it out, or say it like '3pm'.")
    if end is not None and end < start:
        raise ToolError("The end is before the start.")
    return start, end


def _add_event(session: Session, args: dict) -> dict:
    from tessellate.core.config import user_now

    text = str(args.get("text") or "").strip()
    if not text:
        raise ToolError("The event needs a name in `text`.")
    now = user_now(deps.get_config())
    start, end = _span(args, now)
    held = held_reminder(session, text, start)
    if held:
        return held
    detail = reminder_detail.stored({"location": args.get("location") or args.get("place"), "people": args.get("people") if isinstance(args.get("people"), list) else None})
    over = (end or start).replace(tzinfo=None) < now.replace(tzinfo=None)
    event = Reminder(
        text=text[:500], due_at=start, end_at=end, kind="event", done=over, **detail,
    )
    session.add(event)
    session.flush()
    manager.log_action(session, "created", "reminder", event.id, text[:80])
    session.commit()
    return {
        "id": event.id, "text": text, "start": start.isoformat(), "end": end.isoformat() if end else None,
        "location": event.location or None, "people": reminder_detail.people_out(event.people),
        "label": f"📅 Added an event for {start.strftime('%a %d %b %Y %H:%M')}",
    }


def _event_out(r: Reminder, text: str, shut: bool) -> dict:
    """An event as the model reads it; one on a private thing says when it is and nothing else."""
    return {
        "id": r.id, "text": text, "start": r.due_at.isoformat(), "end": r.end_at.isoformat() if r.end_at else None,
        "location": None if shut else r.location or None, "people": [] if shut else reminder_detail.people_out(r.people),
    }


def _list_events(session: Session, args: dict) -> dict:
    limit = max(1, min(int(args.get("limit") or 20), 50))
    offset = max(0, int(args.get("offset") or 0))
    filters = [Reminder.kind == "event"]
    if not args.get("include_past"):
        filters.append(Reminder.done.is_(False))
    rows = session.scalars(select(Reminder).where(*filters).order_by(Reminder.due_at, Reminder.id)).all()
    #: People are a JSON list (sealed in a private space), so the name is matched on the read value, not in SQL.
    texts = reminder_private.reminder_texts(session, rows)
    shut = {i for i, said in texts.items() if said == reminder_private.PRIVATE_REMINDER}
    person = str(args.get("person") or "").strip().casefold()
    if person:
        rows = [r for r in rows if r.id not in shut and any(person in name.casefold() for name in reminder_detail.people_out(r.people))]
    total = len(rows)
    rows = rows[offset:offset + limit]
    events = [_event_out(r, texts[r.id], r.id in shut) for r in rows]
    return {"events": events, "total": total, "offset": offset, "label": f"📅 Listed {len(events)} of {total} events"}


EVENT_SPECS = [
    ToolSpec(
        "add_event",
        "Add a calendar event; give when and end in the user's words.",
        {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "when": {"type": "string"},
                "end": {"type": "string"},
                "location": {"type": "string"},
                "people": _NAMES,
            },
            "required": ["text", "when"],
        },
        _add_event,
    ),
    ToolSpec(
        "list_events",
        "List calendar events.",
        {"type": "object", "properties": {"include_past": {"type": "boolean"}, "person": {"type": "string"}}},
        _list_events,
    ),
]
