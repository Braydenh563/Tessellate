"""Check my private notes (Settings, Privacy and security): is every private note sealed where it is stored?

Read from the stored values, never through the readers that decrypt them, so what this finds is what a copy of
the notebook file would show. Three places: the words in the notebook, the files beside it, and the kept backups,
which are as readable as the note was on the day each was made.
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import Text, and_, case, func, or_, select, type_coerce
from sqlalchemy.orm import Session

from tessellate.core import backup, backup_read, crypto, first_line, vault
from tessellate.core.database import (
    Attachment,
    Document,
    DocumentRevision,
    Entry,
    EntryRevision,
    MediaUpload,
    impersonate_workspace,
)
from tessellate.core.database_base import _SEALED_COLUMNS
from tessellate.entry import private_files

logger = logging.getLogger("tessellate.private_check")

#: At most this many are named; the count is always whole.
NAMED = 20
#: SQLite's own ceiling on bound values, with room to spare.
_CHUNK = 400


def _readable(column):  # noqa: ANN001, ANN202  # a SQL condition
    """True where a sealed column holds something, and it is not ciphertext. A list is stored as JSON, so its
    ciphertext starts one character in."""
    raw = type_coerce(column, Text)
    size = len(crypto.PREFIX)
    held = and_(raw.is_not(None), raw.not_in(("", "[]", "{}", "null", '""')))
    return and_(held, func.substr(raw, 1, size) != crypto.PREFIX, func.substr(raw, 2, size) != crypto.PREFIX)


def _plain_ids(session: Session, model, owner, private) -> set[int]:  # noqa: ANN001
    """The owners (`owner`, a column of `model`) of rows with a sealed column that is readable."""
    columns = [getattr(model, name) for name in _SEALED_COLUMNS.get(model, ())]
    if not columns:
        return set()
    flagged = case((or_(*(_readable(column) for column in columns)), 1), else_=0)
    return {row for row, plain in session.execute(select(owner, flagged).where(private)) if plain}


def _notes(session: Session) -> tuple[int, set[int]]:
    """How many private notes there are, and the ids of those whose words, tags or earlier versions are readable."""
    private = Entry.is_private.is_(True)
    mine = select(Entry.id).where(private)
    total, plain = 0, _plain_ids(session, Entry, Entry.id, private) | _plain_ids(
        session, EntryRevision, EntryRevision.entry_id, EntryRevision.entry_id.in_(mine)
    )
    for note_id, content in session.execute(select(Entry.id, Entry.content).where(private)):
        total += 1
        if content and not crypto.is_encrypted(content):
            plain.add(note_id)
    for note_id, content in session.execute(select(EntryRevision.entry_id, EntryRevision.content).where(EntryRevision.entry_id.in_(mine))):
        if content and not crypto.is_encrypted(content):
            plain.add(note_id)
    return total, plain


def _documents(session: Session) -> tuple[int, set[int]]:
    private = Document.is_private.is_(True)
    mine = select(Document.id).where(private)
    total = session.scalar(select(func.count()).select_from(Document).where(private)) or 0
    return total, _plain_ids(session, Document, Document.id, private) | _plain_ids(
        session, DocumentRevision, DocumentRevision.document_id, DocumentRevision.document_id.in_(mine)
    )


def _files(session: Session) -> tuple[int, set[int], int]:
    """How many files private notes hold, the notes holding a readable one, and the readable pictures with no one note."""
    held = session.scalar(select(func.count()).select_from(Attachment).join(Entry, Entry.id == Attachment.entry_id).where(Entry.is_private.is_(True))) or 0
    held += session.scalar(select(func.count()).select_from(MediaUpload).where(MediaUpload.in_private_note.is_(True))) or 0
    plain, pictures = private_files.readable(session)
    owners = set(session.scalars(select(Attachment.entry_id).where(Attachment.id.in_(plain[:_CHUNK])))) if plain else set()
    return held, owners, len(pictures)


def _readable_backups(session: Session, data_dir: Path) -> list[str]:
    """The kept backups that hold the words of a note that is private now. One that cannot be read holds nothing
    a person could read either, and is said in the log."""
    ids = list(session.scalars(select(Entry.id).where(Entry.is_private.is_(True))))
    if not ids:
        return []
    found = []
    for path in backup.backup_files(data_dir):
        try:
            with backup_read.readable(path) as plain, closing(backup_read.open_file(plain)) as db:
                if _holds_words(db, ids):
                    found.append(path.name)
        except (OSError, sqlite3.Error):
            logger.info("a backup could not be read for the private-note check", exc_info=True)
    return found


def _holds_words(db: sqlite3.Connection, ids: list[int]) -> bool:
    for at in range(0, len(ids), _CHUNK):
        part = ids[at : at + _CHUNK]
        marks = ",".join("?" * len(part))
        for (content,) in db.execute(f"SELECT content FROM entries WHERE id IN ({marks})", part):  # noqa: S608  # only question marks
            if content and not crypto.is_encrypted(content):
                return True
    return False


def _names(session: Session, model, ids: set[int], kind: str) -> list[dict]:  # noqa: ANN001
    """The first few, by name while private notes are open here and as "A private note" while they are not."""
    out = []
    for row in session.scalars(select(model).where(model.id.in_(sorted(ids)[:NAMED]))):
        label = ""
        if vault.key() is not None:
            words = row.title if kind == "document" else row.content
            if crypto.is_encrypted(words or ""):
                words = crypto.decrypt(vault.key(), words)
            label = first_line.unmarked(words)
        out.append({"kind": kind, "id": row.id, "label": label[:120] or f"A private {kind}"})
    return out


def check(session: Session, data_dir: Path) -> dict:
    """What is private, and what of it could be read without the password."""
    with impersonate_workspace(session, ""):
        notes, plain_notes = _notes(session)
        documents, plain_documents = _documents(session)
        files, owners, pictures = _files(session)
        backups = _readable_backups(session, data_dir)
        unsealed = _names(session, Entry, plain_notes | owners, "note") + _names(session, Document, plain_documents, "document")
    return {
        "notes": notes,
        "documents": documents,
        "files": files,
        "unsealed_count": len(plain_notes | owners) + len(plain_documents) + pictures,
        "unsealed": unsealed[:NAMED],
        "pictures": pictures,
        "backups": backups,
    }
