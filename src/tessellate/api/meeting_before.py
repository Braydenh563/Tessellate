"""What to know before a meeting: how the last one ended, what is open with each person coming, a birthday near it.

All of it is read from the notes and the contacts as they stand, with no model. A meeting whose day has gone by says
nothing: what it left open is on its own page."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from tessellate.api import contact_between
from tessellate.entry import manager, meeting_page, meeting_people, meeting_reminder, people, private_space, task_lines
from tessellate.entry import meetings as shape
from tessellate.repo import address_book, contacts
from tessellate.repo import meetings as meeting_repo
from tessellate.repo import reminders as reminder_repo

#: Decisions and open items carried from the last one: a glance, and its own sheet has the rest.
MOST_LINES = 6
#: Promises for each person coming.
MOST_EACH = 3
#: A birthday this many days either side of the meeting is worth a word at it.
NEAR = 7

NOTHING: dict = {"remind": None, "last": None, "people": [], "birthdays": []}


def reminders_by_task(session: Session, entry_id: int) -> dict:
    """The note's reminders by the task each names, so an item already turned into one says so instead of offering
    to make a second."""
    return {task_lines.key(r.text or ""): r for r in reminder_repo.on_note(session, entry_id)}


def known_names(session: Session, content: str) -> list[str]:
    """Who an action can be named for: the people there, and the contacts."""
    return [*shape.attendees(content), *(person.name for person in people.known(session).people if person.contact)]


def action_rows(session: Session, entry_id: int, content: str) -> list[dict]:
    """The meeting's action items as the sheet draws them, each with the reminder it already has."""
    made = reminders_by_task(session, entry_id)
    rows = []
    for item in shape.action_items(content):
        reminder = made.get(task_lines.key(item["text"]))
        rows.append(
            {
                **item,
                #: The line's own words name it for a tick; `text` is them as said, without a priority's mark.
                "words": item["text"],
                "text": task_lines.said(item["text"]),
                "reminder_id": reminder.id if reminder else None,
                "reminder_due": reminder.due_at.isoformat() if reminder else None,
            }
        )
    return rows


def _not_reached(content: str) -> list[str]:
    """The points it never got to; none when no point was ticked and Finish never pressed: it may just never have been
    written up."""
    points = meeting_page.read_page(content)["agenda"]
    return [point["text"] for point in points if not point["done"]] if shape.finished_at(content) or any(point["done"] for point in points) else []


def _last(session: Session, meeting: meeting_people.Meeting | None) -> dict | None:
    if meeting is None:
        return None
    left = [row for row in action_rows(session, meeting.id, meeting.content) if not row["done"]]
    #: The owner by the whole name, as the page itself says it (L-general-12005).
    kept, held = known_names(session, meeting.content), meeting.starts or meeting_people.now()
    for row in left:
        row["owner"] = meeting_page.as_read(row["text"], held, kept)["owner"] or row["owner"]
    return {
        "id": meeting.id,
        "title": meeting.title,
        "at": meeting.at,
        "decisions": shape.section_items(meeting.content, shape.DECISIONS)[:MOST_LINES],
        "points": _not_reached(meeting.content)[:MOST_LINES],
        "open": left[:MOST_LINES],
        "open_total": len(left),
    }


def _remind(session: Session, entry, meeting: meeting_people.Meeting, now) -> dict | None:  # noqa: ANN001
    """Its own reminder, `id` null when it could have one; None for a day with no time, or one that has begun."""
    if ":" not in meeting.at or meeting.starts is None or meeting.starts <= now:
        return None
    there = meeting_reminder.of(session, entry)
    minutes = meeting_reminder.BEFORE_MINUTES if there is None else there.alert_minutes or 0
    return {"id": there.id if there else None, "minutes": minutes}


def _known(session: Session, person: people.Person | None) -> list[dict]:
    """What was written down about somebody to be known in the room: "Allergy: nuts"."""
    if not (person and person.contact):
        return []
    return [field for field in contacts.known_fields(session, person.contact) if field["value"]][:MOST_EACH]


def _coming(session: Session, meeting, directory: people.Directory, met: list, last_id: int | None) -> list[dict]:  # noqa: ANN001
    """Each person coming who has something open with you, something noted about them, or was met before; what the last meeting left open is said once, above."""
    rows = []
    for written in meeting.attendees:
        person = directory.named(written)
        names = [written.strip().lstrip("@"), *(person.names if person else ())]
        open_now = [p for p in contact_between.open_promises(session, names) if p["entry_id"] not in (last_id, meeting.id)]
        held = [m for m in meeting_people.of(directory, person, met) if not m["coming"] and m["id"] != meeting.id]
        known = _known(session, person)
        if open_now or held or known:
            rows.append(
                {
                    "name": person.name if person else names[0],
                    "contact": person.contact if person else None,
                    "promises": open_now[:MOST_EACH],
                    "more": max(0, len(open_now) - MOST_EACH),
                    "known": known,
                    "last_met": {key: held[0][key] for key in ("id", "title", "at")} if held else None,
                }
            )
    return rows


def _privately(session: Session, entry) -> dict:  # noqa: ANN001
    """A private meeting looks back only at the private ones beside it, and says nothing of anybody."""
    beside = private_space.is_private_space(session, entry.workspace_id)
    held = [
        meeting_people.read(other)
        for other in meeting_repo.private_notes(session)
        if private_space.is_private_space(session, other.workspace_id) == beside
    ]
    met = [meeting for meeting in held if meeting.starts and shape.is_meeting(meeting.content)]
    last = meeting_people.last_time(meeting_people.read(entry), people.known(session), met)
    return {**NOTHING, "last": _last(session, last)}


def before(session: Session, entry) -> dict:  # noqa: ANN001
    if manager.note_is_sealed(entry.is_private):
        return NOTHING
    meeting = meeting_people.read(entry)
    now = meeting_people.now()
    starts = meeting.starts or now
    if starts.date() < now.date():
        return NOTHING
    if entry.is_private:
        return _privately(session, entry)
    directory = people.known(session)
    met = meeting_people.every(session)
    last = meeting_people.last_time(meeting, directory, met)
    contacts = {person.contact for name in meeting.attendees if (person := directory.named(name)) and person.contact}
    born = address_book.birthdays(session, starts.date() - timedelta(days=NEAR), starts.date() + timedelta(days=NEAR)) if contacts else []
    return {
        "remind": _remind(session, entry, meeting, now),
        "last": _last(session, last),
        "people": _coming(session, meeting, directory, met, last.id if last else None),
        "birthdays": [row for row in born if row["contact_id"] in contacts],
    }
