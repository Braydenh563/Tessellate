"""A reminder that copied a private note's words says so instead, because a reminder prints its words when due.

Nothing a person wrote is lost: only the app's own shapes are replaced ("Follow up: <the note's opening>", an exact
copy of the whole note, or words the client said it took from the note), and what was replaced is kept on the row,
sealed with the vault key, so making the note readable puts it back. A private space's reminders are sealed with the
space and announced without their words, so they are left."""

from __future__ import annotations

import hashlib
import importlib
import json
import re

from sqlalchemy import select
from sqlalchemy import text as sql
from sqlalchemy.orm import Session, object_session

from tessellate.core.database import Entry, Reminder
from tessellate.core.database_base import seal_mark
from tessellate.repo import Conflict

PRIVATE_NOTE_REMINDER = "Follow up on a private note"
LOCKED = 'Unlock the app first: a reminder starting "Follow up:" on a private note has to be checked against it.'
_PREFIX = "Follow up: "
_FRONT_MATTER = re.compile(r"\A---[ \t]*\n.*?^---[ \t]*(?:\n|\Z)", re.S | re.M)


def _flat(words: str) -> str:
    """As a one-line input keeps them: line breaks dropped, ends trimmed."""
    return words.replace("\r", "").replace("\n", "").strip()


def _body(note: str) -> str:
    return _FRONT_MATTER.sub("", note).strip()


def exact_copy(words: str, note: str) -> bool:
    return bool(_flat(words)) and _flat(words) in (_flat(note), _flat(_body(note)))


def _follow_up_of(words: str, note: str) -> bool:
    """"Follow up: <preview>", the preview taken from the note's start: one of the app's own two cuts (39 and an
    ellipsis, or 60), else ending on a word boundary."""
    if not words.startswith(_PREFIX):
        return False
    said = _flat(words[len(_PREFIX) :])
    cut = said.endswith("…")
    said = said.removesuffix("…").rstrip()
    body = _body(note)
    if not said or not body:
        return False
    if len(body) > 40 and cut and said == _flat(body[:39]):
        return True
    if not cut and len(body) > 60 and said == _flat(body[:60]):
        return True
    spaced = " ".join(said.split())
    for start in (body, re.sub(r"^#{1,6}[ \t]+", "", body)):
        held = " ".join(start.split())
        if held.startswith(spaced) and (len(held) == len(spaced) or not (held[len(spaced)].isalnum() and spaced[-1].isalnum())):
            return True
    return False


def app_text(words: str, note: str) -> bool:
    return exact_copy(words, note) or _follow_up_of(words, note)


def _mark(words: str) -> str:
    return "sha:" + hashlib.sha256(words.encode("utf-8")).hexdigest()


def _kept(reminder: Reminder) -> dict:
    """What sealing replaced; {} when there is nothing, or the vault is locked."""
    held = reminder.kept_words or ""
    if not held.startswith("{"):
        return {}
    try:
        return json.loads(held)
    except ValueError:
        return {}


def said(reminder: Reminder) -> str:
    """The reminder's words before sealing replaced them: what tells which item of a note it was made from."""
    return _kept(reminder).get("text") or reminder.text or ""


def _space_private(session: Session, entry: Entry) -> bool:
    from tessellate.entry import private_space

    return private_space.is_private_space(session, entry.workspace_id)


def _seal(reminder: Reminder, note: str, *, taken: bool = False, fields: tuple = ("text", "description")) -> None:
    """Replace what `reminder` copied from `note`, keeping it sealed. Needs the key."""
    kept = _kept(reminder)
    text = reminder.text or ""
    made = taken or reminder.kept_words == _mark(text)
    if "text" in fields and text != PRIVATE_NOTE_REMINDER and (made or app_text(text, note)):
        kept.update(text=text, made=made)
        reminder.text = PRIVATE_NOTE_REMINDER
    if "description" in fields and reminder.description and exact_copy(reminder.description, note):
        kept["description"] = reminder.description
        reminder.description = ""
    if kept:
        reminder.kept_words = seal_mark(json.dumps(kept))
    elif (reminder.kept_words or "").startswith("sha:"):
        reminder.kept_words = None  # edited since: the person's own words now


def guard(session: Session, reminder: Reminder, *, from_note: bool = False, fields: tuple = ("text", "description")) -> None:
    """Words about to be written to a reminder (`fields`: those that changed), checked against its note.
    `from_note`: the client took the text from the note (a selection, a suggestion, an action item)."""
    from tessellate.core import vault
    from tessellate.entry.manager_text import readable_content

    with session.no_autoflush:
        entry = session.get(Entry, reminder.entry_id) if reminder.entry_id is not None else None
        if entry is None or _space_private(session, entry):
            return
        if not entry.is_private:
            if from_note and "text" in fields:
                reminder.kept_words = _mark(reminder.text or "")
            return
        if vault.key() is not None:
            _seal(reminder, readable_content(entry), taken=from_note and "text" in fields, fields=fields)
        elif from_note and "text" in fields:
            reminder.text = PRIVATE_NOTE_REMINDER  # nothing is lost: the words are the note's
        elif "text" in fields and (reminder.text or "").startswith(_PREFIX.rstrip()):
            raise Conflict(LOCKED)


def _on_note(session: Session, entry_id: int) -> list[Reminder]:
    from tessellate.entry.bin import including_binned

    with including_binned(session):
        return list(session.scalars(select(Reminder).where(Reminder.entry_id == entry_id)))


def seal_for(session: Session, entry: Entry, note: str) -> None:
    """A note is being sealed: its reminders, binned ones too. Due and repeat stay."""
    if _space_private(session, entry):
        return
    for reminder in _on_note(session, entry.id):
        _seal(reminder, note)
    session.flush()


def _give_back(reminder: Reminder) -> bool:
    """Put back what sealing replaced, unless it has been rewritten since. Needs the key."""
    kept = _kept(reminder)
    if not kept:
        return False
    if "text" in kept and reminder.text == PRIVATE_NOTE_REMINDER:
        reminder.text = kept["text"]
        reminder.kept_words = _mark(kept["text"]) if kept.get("made") else None
        if "description" not in kept or reminder.description:
            return True
    if "description" in kept and not reminder.description:
        reminder.description = kept["description"]
        if "text" not in kept:
            reminder.kept_words = None
    return True


def _restored(session: Session, reminders: list[Reminder]) -> None:
    search_index = importlib.import_module("tessellate.search.index")
    for reminder in reminders:
        if _give_back(reminder):
            search_index.touch(session, "reminders", reminder.id)
    session.flush()


def restore_for(session: Session, entry: Entry) -> None:
    """The note is readable again."""
    _restored(session, _on_note(session, entry.id))


def release(session: Session, entry_ids: list[int]) -> None:
    """These notes are being deleted for good: their reminders get the words back first. With the vault locked the
    words stay sealed on the reminder, and `restore_orphans` gives them back at the next unlock."""
    for entry_id in entry_ids:
        _restored(session, _on_note(session, entry_id))


def restore_orphans(session: Session) -> None:
    """Reminders whose private note was deleted while the vault was locked. Needs the key."""
    from tessellate.entry.bin import including_binned

    #: Not only the placeholder: a reminder in the person's own words may have had the note as its description.
    waiting = select(Reminder).where(Reminder.entry_id.is_(None), Reminder.kept_words.is_not(None))
    with including_binned(session):
        _restored(session, list(session.scalars(waiting)))


def carried(reminder: Reminder) -> str | None:
    """`kept_words` for an export: readable while the vault is open (as the note's text is), its sealed text while
    it is locked, so a restored copy gets the words back either way."""
    if reminder.kept_words:
        return reminder.kept_words
    session = object_session(reminder)
    return session.execute(sql("SELECT kept_words FROM reminders WHERE id = :i"), {"i": reminder.id}).scalar() or None


def take_in(reminder: Reminder) -> None:
    """A restored row: readable kept words are sealed again on the way in."""
    if (reminder.kept_words or "").startswith("{"):
        reminder.kept_words = seal_mark(reminder.kept_words)
