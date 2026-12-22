"""Whose private words are these: for text the browser hands back without saying where it came from (a writing-desk
draft stored by an earlier build). The answer only ever makes a thing private, so a doubt is answered with the note."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.entry.bin import including_binned
from tessellate.entry.manager_text import readable_content

#: A line this long is the note's own wherever it appears; a shorter one only counts as a whole line of the text.
_OWN = 20
_SHORT = 8


def source_of(session: Session, text: str, note_ids: list[int]) -> int | None:
    """The private note among `note_ids`, else one whose words are in `text`. None when neither."""
    lines = {line.strip() for line in text.splitlines()}
    with including_binned(session):
        for note_id in note_ids:
            entry = session.get(Entry, note_id)
            if entry is not None and entry.is_private:
                return entry.id
        for entry in session.scalars(select(Entry).where(Entry.is_private.is_(True))):
            for line in (part.strip() for part in readable_content(entry).splitlines()):
                if (len(line) >= _OWN and line in text) or (len(line) >= _SHORT and line in lines):
                    return entry.id
    return None
