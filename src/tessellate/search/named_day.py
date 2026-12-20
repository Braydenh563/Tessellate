"""A day asked by its name ("am I working on christmas day?") that no note was written on (L-chat-746).

The question reads as a date and nothing was written that day, so the window is empty; the notes that
*say* the day's name ("I have Christmas Day off") are the answer's candidates, not an empty miss."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.clock_words import phrase_words
from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape


def notes_saying(session: Session, when_phrase: str, limit: int) -> list[Entry]:
    """Notes whose text holds the day's name, newest first."""
    said = phrase_words(when_phrase)
    if not said:
        return []
    return list(
        session.scalars(
            select(Entry)
            .where(
                Entry.is_deleted == False,  # noqa: E712
                Entry.is_private == False,  # noqa: E712
                Entry.content.ilike(f"%{like_escape(said)}%", escape=LIKE_ESCAPE),
            )
            .order_by(Entry.created_at.desc(), Entry.id.desc())
            .limit(limit)
        )
    )
