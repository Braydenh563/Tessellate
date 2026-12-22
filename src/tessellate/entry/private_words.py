"""The private notes' words, for text the browser holds without knowing where it came from (a writing-desk draft
stored by an earlier build). The browser compares them there, so the draft's own words are not sent anywhere."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.entry.bin import including_binned
from tessellate.entry.manager_text import readable_content


def private_words(session: Session) -> list[dict]:
    """Every private note, binned ones too: a draft outlives the note it was carried on from."""
    with including_binned(session):
        notes = session.scalars(select(Entry).where(Entry.is_private.is_(True)))
        return [{"id": note.id, "content": readable_content(note)} for note in notes]
