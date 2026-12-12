"""How many private notes, how many notes in the bin: the count of a kind the total leaves out.

"How many private notes" answered "You have 199 notes" (L-general-469): the qualifier was a word the
count skipped. Each kind answers its own subset, a number and never a title; the plain total is
`manager.count_notes`, the one definition every count uses."""

from __future__ import annotations

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.entry import manager

_PRIVATE = re.compile(r"\bprivate (?:notes?|entries)\b|\bnotes? (?:that (?:are|is) )?(?:marked |set )?(?:as )?private\b")
_BINNED = re.compile(r"\b(?:deleted|binned|trashed) (?:notes?|entries)\b|\bnotes? (?:(?:are|is|do i have|have i got) )?(?:in|from|inside) (?:the |my )?(?:bin|trash|recycle bin)\b|\b(?:bin|trash) (?:holds?|has|contains?)\b")


def _plural(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def answer(text: str, session: Session) -> tuple[str, str, list[dict]] | None:
    """(kind, sentence, sources) for a count of private or binned notes; None for any other count."""
    if _PRIVATE.search(text):
        query = manager.note_filter(select(func.count()).select_from(Entry)).where(Entry.is_private.is_(True))
        n = session.scalar(query) or 0
        return "private-count", f"You have {_plural(n, 'private note')}.", [{"label": "private notes", "count": n}]
    if _BINNED.search(text):
        query = select(func.count()).select_from(Entry).where(Entry.deleted_at.is_not(None), Entry.is_board.is_(False), Entry.is_draft.is_(False))
        n = session.scalar(query) or 0
        return "bin-count", f"You have {_plural(n, 'note')} in the bin.", [{"label": "notes in the bin", "count": n}]
    return None
