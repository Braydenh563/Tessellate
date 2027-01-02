"""What a later note changed, as a note's card and a reminder's row are given it (`ai/moved_on.py` finds it).

Each side is the person's own words with the day it was written. "Not the same thing" is remembered with the other
offers' noes (`library_offers`), and one said no to is as if it had never been found.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from tessellate.ai import moved_on, promises, study
from tessellate.api import library_offers
from tessellate.core import config
from tessellate.entry.manager_text import plain_label
from tessellate.repo import reminders as reminder_repo

#: Lines on one card: a note that is changed line by line says its newest few.
_MOST = 3
_SAID_MOST = 160


def _standing(session: Session) -> tuple[moved_on.Ledger, set[str]]:
    return moved_on.ledger(session), set(library_offers.kept_back())


def _line(change: moved_on.Change, note_id: int) -> dict:
    since = change.was.note.id == note_id
    other = change.now if since else change.was
    said, title = plain_label(other.quoted, _SAID_MOST), study.note_title(other.note.content)
    return {
        "key": change.key,
        #: "since": a later note changed this one. "changes": this one changed an earlier note.
        "way": "since" if since else "changes",
        "entry_id": other.note.id,
        "said": said,
        #: A one-line note is its own name, and saying it twice only makes the line longer.
        "title": "" if title.rstrip(".…") in said or said.rstrip(".…") in title else title,
        "on": other.at.date().isoformat(),
    }


def for_notes(session: Session, ids: list[int]) -> dict[int, list[dict]]:
    """`{note id: its lines}`, newest first, for those of `ids` that have any."""
    ledger, no = _standing(session)
    out: dict[int, list[dict]] = {}
    for note_id in ids:
        lines: dict[str, dict] = {}
        for change in reversed(ledger.of.get(note_id, ())):
            if change.key not in no and change.was.note.id != change.now.note.id:
                lines.setdefault(change.key, _line(change, note_id))
        if lines:
            out[note_id] = list(lines.values())[:_MOST]
    _with_reminders(session, out)
    return out


def _with_reminders(session: Session, lines: dict[int, list[dict]]) -> None:
    """Each "changes" line of a note with the open reminder still set for the old day, so the note that moved the day
    can move it too."""
    asked = {line["entry_id"] for of in lines.values() for line in of if line["way"] == "changes"}
    if not asked:
        return
    waiting = reminder_repo.open_on_notes(session, sorted(asked))
    said = for_reminders(session, waiting)
    by_key = {said[r.id]["key"]: (r, said[r.id]["to"]) for r in reversed(waiting) if r.id in said}
    for line in (line for of in lines.values() for line in of if line["way"] == "changes" and line["key"] in by_key):
        reminder, to = by_key[line["key"]]
        line["reminder"] = {"id": reminder.id, "text": reminder.text, "due_at": reminder.due_at.replace(tzinfo=timezone.utc).isoformat(), "to": to}


def of_note(session: Session, note_id: int, read: list[dict] | None) -> list[dict]:
    """One note's lines; `read` when a list already has them."""
    return for_notes(session, [note_id]).get(note_id, []) if read is None else read


def for_rows(session: Session, reminders: list) -> dict[int, dict]:
    """What a reminder's row is told by a later note: a day moved or called off, or the thing done (that one first)."""
    return {**for_reminders(session, reminders), **_done_since(session, reminders)}


def _done_since(session: Session, reminders: list) -> dict[int, dict]:
    """`{reminder id: the later note that says what it asks for is done}`, from the promises those notes keep."""
    asked = [r for r in reminders if not r.done and (r.recurring or "none") == "none" and r.document_id is None]
    if not asked:
        return {}
    book, no, found = promises.ledger(session), set(library_offers.kept_back()), {}
    for reminder in asked:
        made = reminder.created_at.replace(tzinfo=timezone.utc)
        promise = promises.done_by_a_note(book, reminder.text, reminder.entry_id, made)
        key = promise and f"done:{promise.id}"
        if not key or key in no:
            continue
        said = promise.evidence
        words, title = plain_label(said.line.quote, _SAID_MOST), book.title(said.entry_id)
        found[reminder.id] = {
            "key": key, "way": "since", "done": True, "entry_id": said.entry_id, "said": words,
            "title": "" if title.rstrip(".…") in words or words.rstrip(".…") in title else title,
            "on": said.at.date().isoformat(),
        }
    return found


def for_reminders(session: Session, reminders: list) -> dict[int, dict]:
    """`{reminder id: what a later note says of the day it was set for}`, for the open ones made from a note."""
    asked = [r for r in reminders if not r.done and r.entry_id is not None and (r.recurring or "none") == "none"]
    if not asked:
        return {}
    ledger, no = _standing(session)
    found = ((r.id, _for_reminder(ledger, no, r)) for r in asked)
    return {number: said for number, said in found if said}


def _for_reminder(ledger: moved_on.Ledger, no: set[str], reminder) -> dict | None:  # noqa: ANN001
    """The change with the time the reminder would move to; no time when the thing was called off or has no day to come."""
    due = config.loaded_users_clock(reminder.due_at)
    change = ledger.moved_day(reminder.entry_id, due.date(), no)
    if change is None:
        return None
    line = _line(change, reminder.entry_id)
    to = _moved_to(change, due) if change.kind == moved_on.DATE else None
    return {**line, "off": change.kind == moved_on.OFF, "to": to and to.astimezone(timezone.utc).isoformat()}


def _moved_to(change: moved_on.Change, due: datetime) -> datetime | None:
    """The same time on the new day, or the new note's own time where it says one and the reminder rang at the old one's."""
    was, now = change.was.value, change.now.value
    to = due + timedelta(days=(now.date() - was.date()).days)
    if now.time() != datetime.min.time() and due.time() == was.time():
        to = to.replace(hour=now.hour, minute=now.minute)
    return to if to > config.loaded_user_now() else None
