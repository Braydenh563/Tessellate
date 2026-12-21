"""The "show me something cool" answer: one thing from the notebook, never a question back (L-chat-1649).
Split from composer_kinds.py to keep that file under its size cap."""

from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import activity


def _name(kind: str, ident: int, title: str) -> str:
    from tessellate.ai.composer_kinds import _name as named

    return named(kind, ident, title)


#: "show me smth cool": one thing from the notebook, never a question back (L-chat-1649).
_SHOW_SOMETHING = re.compile(
    r"^(?:(?:please|pls|can you|could you)\s+)*(?:show|give|get|find|pick|tell) me (?:smth|something|somethin|sumthing)"
    r"(?: (?:cool|fun|nice|interesting|neat|new|different|good|awesome|special|random))?(?: for me| now| please)?\W*$", re.I)


def _show_pool(session: Session, notes: list, today: date) -> tuple[list, list[tuple[int, int]]]:
    """The notes written on this day in an earlier year, and the linked pairs of public notes."""
    from tessellate.core.database import EntryLink

    same_day = [e for e in notes if e.created_at and (e.created_at.month, e.created_at.day) == (today.month, today.day) and e.created_at.year < today.year]
    ids = {e.id for e in notes}
    pairs = [(a.source_entry_id, a.target_entry_id) for a in session.scalars(select(EntryLink).order_by(EntryLink.id)) if a.source_entry_id in ids and a.target_entry_id in ids]
    return same_day, pairs


def show_something(session: Session, typed: str, now: datetime) -> str | None:
    """One thing worth a look, by the clock among what the notebook has: a note written on this day in an
    earlier year, the oldest note (the forgotten one), two notes that are linked. An empty notebook says so."""
    from tessellate.core.database import Entry

    if not _SHOW_SOMETHING.match(" ".join(str(typed or "").split())):
        return None
    notes = session.scalars(select(Entry).where(Entry.is_board == False, Entry.is_deleted == False, Entry.is_private == False).order_by(Entry.created_at, Entry.id)).all()  # noqa: E712
    if not notes:
        return "You have no notes yet, so there is nothing to show. Make one with “note:” and your words."
    today = now.date()
    same_day, pairs = _show_pool(session, notes, today)
    angles = [name for name, have in (("day", same_day), ("old", notes), ("link", pairs)) if have]
    tick = int(now.timestamp() * 1000)
    angle = angles[tick % len(angles)]
    by_id = {e.id: e for e in notes}

    def named(e) -> str:
        return _name("note", e.id, activity._title_of(e.content))

    if angle == "day":
        e = same_day[tick % len(same_day)]
        years = today.year - e.created_at.year
        return f"On this day {years} year{'s' if years != 1 else ''} ago you wrote:\n\n- {named(e)}"
    if angle == "link":
        a, b = pairs[tick % len(pairs)]
        return f"Two of your notes are linked, and you may not have seen them together:\n\n- {named(by_id[a])}\n- {named(by_id[b])}"
    days = (today - notes[0].created_at.date()).days if notes[0].created_at else 0
    return f"Here is your oldest note, written {days} day{'s' if days != 1 else ''} ago:\n\n- {named(notes[0])}"
