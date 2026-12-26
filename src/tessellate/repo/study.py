"""The study documents (quizzes and flashcard decks kept in the Library, L-chat-285): the reads and the one
add behind `api/study_sets.py`. They are `Document` rows marked in `properties`; see `repo/documents.py` for
the rows themselves and `repo/__init__.py` for the rules every repository keeps (flush, never commit)."""

from __future__ import annotations

import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Document, Entry


def record_of(properties: str | None) -> dict | None:
    """The study record a document's properties carry, or None for a plain document."""
    try:
        found = json.loads(properties or "{}").get("study")
    except (ValueError, TypeError, AttributeError):
        return None
    return found if isinstance(found, dict) and found.get("kind") in ("quiz", "deck") else None


def marked_rows(session: Session, *, live_only: bool = True):
    """Documents whose properties mention a study record; the caller keeps the ones that really are."""
    query = select(Document).where(Document.properties.like("%study%"))
    if live_only:
        query = query.where(Document.deleted_at.is_(None))
    return session.scalars(query)


def all_open(session: Session, note_ids: list[int]) -> bool:
    """Whether every one of these notes can still be read and none is private (a set made from them may be named)."""
    ids = set(note_ids)
    if not ids:
        return True
    return session.scalar(select(func.count(Entry.id)).where(Entry.id.in_(ids), Entry.is_private.is_(False))) == len(ids)


def add(session: Session, title: str) -> Document:
    """A new markdown document with this title, in the session."""
    doc = Document(title=title, file_type="md")
    session.add(doc)
    return doc


def plain_document_count(session: Session) -> int:
    """How many documents are documents, less the quizzes and decks kept as study sets: Chat's "how many
    documents" counts as the Library does (L-chat-758), not every row the Library keeps a set in."""
    total = session.scalar(select(func.count(Document.id))) or 0
    return total - sum(1 for d in marked_rows(session, live_only=False) if record_of(d.properties))
