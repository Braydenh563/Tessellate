"""What a save is refused for when it would put a private note's words where they can be read."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.entry.schemas import EntryUpdate
from tessellate.core.database import Entry
from tessellate.entry import private_space, private_words


def refuse_private_write(session: Session, entry: Entry, body: EntryUpdate) -> None:
    """Words from a private note are never written into a readable one (the writing desk carrying a note on)."""
    if not body.from_desk or body.content is None or entry.is_private or private_space.is_private_space(session, entry.workspace_id):
        return
    if private_words.made_from_private(session, (body.from_note_id, *body.from_ids), body.content):
        raise HTTPException(status_code=409, detail="These words are private, and this note is not.")


def refuse_private_split(session: Session, ids: list[int] | None, desk_words: str | None = None) -> None:
    if private_words.made_from_private(session, ids or [], desk_words):
        raise HTTPException(status_code=422, detail="A private note's words stay in the note: make it public to split it.")
