"""The study documents (quizzes and flashcard decks kept in the Library, L-chat-285): the reads and the one
add behind `api/study_sets.py`. They are `Document` rows marked in `properties`; see `repo/documents.py` for
the rows themselves and `repo/__init__.py` for the rules every repository keeps (flush, never commit)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Document


def marked_rows(session: Session, *, live_only: bool = True):
    """Documents whose properties mention a study record; the caller keeps the ones that really are."""
    query = select(Document).where(Document.properties.like("%study%"))
    if live_only:
        query = query.where(Document.deleted_at.is_(None))
    return session.scalars(query)


def add(session: Session, title: str) -> Document:
    """A new markdown document with this title, in the session."""
    doc = Document(title=title, file_type="md")
    session.add(doc)
    return doc
