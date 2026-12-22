"""One note taken back from a backup (L-general-4745), where Restore swaps the whole notebook.

The backup is opened read-only, with SQL naming only columns every backup has: it may be from an
older version, and nothing here may migrate or write it. A private note is listed only while its
words can be read, and a note made private since the backup counts as private here too, though the
backup holds it in the clear. What comes back is a new note, saved the way any note is
(`capture.create`), so a private space, the filer and the search all treat it as one.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import backup, crypto, vault
from tessellate.core.database import Entry, impersonate_workspace
from tessellate.entry.manager_text import display_title, plain_label

#: The most rows one look answers with; the search reaches the rest.
SHOWN = 60

_COLUMNS = (
    "SELECT e.id, e.content, e.tags, e.is_private, e.created_at, e.updated_at, c.name"
    " FROM entries e LEFT JOIN categories c ON c.id = e.category_id"
    " WHERE e.is_deleted = 0 AND e.archived_at IS NULL AND e.is_draft = 0 AND e.is_board = 0 AND TRIM(e.content) != ''"
)


class Unreadable(ValueError):
    """The backup file cannot be read; its words are for the person."""


@dataclass
class Kept:
    """One note as the backup holds it, its words readable."""

    id: int
    content: str
    tags: list[str]
    category: str | None
    is_private: bool
    created_at: str
    updated_at: str
    #: "gone" (not here now), "bin", "changed" or "same", beside the notebook as it is.
    state: str
    #: The same note in the notebook now, None when it is not there.
    here: int | None


def _words(value: str | None) -> str | None:
    """`value` as text; None when it is sealed and this session cannot open it."""
    if not value or not crypto.is_encrypted(value):
        return value or ""
    key = vault.key()
    if key is None:
        return None
    try:
        return crypto.decrypt(key, value)
    except crypto.DecryptionError:
        return None


def _live(session: Session) -> dict[int, tuple]:
    """Every note here now by id, in every space and the bin."""
    with impersonate_workspace(session, "all"):
        rows = session.execute(select(Entry.id, Entry.content, Entry.is_private, Entry.is_deleted, Entry.created_at)).all()
    return {row.id: row for row in rows}


def _state(now: tuple | None, text: str) -> str:
    """How the note stands in the notebook today beside its words in the backup."""
    if now is None:
        return "gone"
    if now.is_deleted:
        return "bin"
    return "same" if _words(now.content) == text else "changed"


def _labels(tags: str | None) -> list[str]:
    try:
        return [str(tag) for tag in json.loads(_words(tags) or "[]")]
    except ValueError:
        return []


def _kept(row: tuple, live: dict[int, tuple]) -> Kept | None:
    """The row as a `Kept`, or None when its words are not for this session."""
    number, content, tags, private, created, updated, category = row
    now = live.get(number)
    #: An id is used again after a reset, so the same note is the same id made at the same moment.
    if now is not None and now.created_at != _when(created):
        now = None
    private = bool(private) or bool(now is not None and now.is_private)
    text = _words(content)
    if text is None or (private and vault.key() is None):
        return None
    edited = _when(updated)
    return Kept(number, text, _labels(tags), _words(category) or None, private, created, edited.isoformat() if edited else "", _state(now, text), now.id if now is not None else None)


def _when(stored: str | None) -> datetime | None:
    """A stored time as the app's own columns read it: SQLite keeps UTC without saying so."""
    try:
        return datetime.fromisoformat(stored).replace(tzinfo=UTC) if stored else None
    except ValueError:
        return None


def _rows(path: Path, only: int | None = None) -> Iterator[tuple]:
    try:
        with backup.readable(path) as plain, closing(sqlite3.connect(f"file:{plain}?mode=ro", uri=True)) as old:
            yield from old.execute(_COLUMNS + (" AND e.id = ?" if only is not None else ""), () if only is None else (only,))
    except (OSError, sqlite3.Error) as exc:
        raise Unreadable("That backup is damaged and can’t be read. Try another one.") from exc


def _preview(note: Kept, title: str) -> str:
    """The first words after the title."""
    body = plain_label(re.sub(r"\s+", " ", re.sub(r"^\s*#{1,6}[ \t].*", "", note.content, count=1)), 160)
    return "" if body == title else body


def look(session: Session, path: Path, term: str = "") -> dict:
    """The backup's notes that hold every word of `term`: what differs from the notebook first,
    then the newest edit first."""
    live = _live(session)
    wanted = term.casefold().split()
    found: list[Kept] = []
    locked = 0
    for row in _rows(path):
        note = _kept(row, live)
        if note is None:
            locked += 1
            continue
        text = f"{note.content}\n{note.category or ''}\n{' '.join(note.tags)}".casefold()
        if all(word in text for word in wanted):
            found.append(note)
    found.sort(key=lambda note: note.updated_at or "", reverse=True)
    found.sort(key=lambda note: note.state == "same")
    rows = []
    for note in found[:SHOWN]:
        title = display_title(note.content, 120)
        rows.append({
            "id": note.id, "title": title, "preview": _preview(note, title), "category": note.category,
            "is_private": note.is_private, "updated_at": note.updated_at, "state": note.state,
        })
    return {"notes": rows, "total": len(found), "locked": locked}


def one(session: Session, path: Path, note_id: int) -> Kept | None:
    """One note of the backup, whole. None when it is not there or not for this session."""
    row = next(iter(list(_rows(path, note_id))), None)
    return _kept(row, _live(session)) if row else None


def copy_text(note: Kept) -> str:
    """The text a copy starts with: "(copy)" on its title while the note itself is still here, as
    Duplicate names one, so a [[link]] by name still means one note."""
    if note.state in {"gone", "bin"}:
        return note.content
    return re.sub(r"\A(\s*#[ \t]+\S[^\n]*?)[ \t]*(?=\n|\Z)", r"\1 (copy)", note.content, count=1)


def keep_day(session: Session, entry: Entry, note: Kept) -> None:
    """The copy on the day the note was written, and "tomorrow" in it read from that day."""
    from tessellate.entry import manager

    written = _when(note.created_at)
    if written is None:
        return
    entry.created_at = written
    if not entry.is_private:
        manager.record_dates(session, entry, now=written)
    session.commit()
