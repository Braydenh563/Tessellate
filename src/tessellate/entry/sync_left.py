"""What a sync leaves on this computer, in one line (audit c3, 2026-12-22): three reminders here were none there, and
only the changes that did arrive were counted. Counts, never titles, so a locked private space gives nothing away."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Attachment, Bookmark, Contact, Conversation, Document, Entry, Goal, Recording, impersonate_workspace
from tessellate.entry import sync_kinds, sync_rows

#: What no sync carries: (its table, its name). A kind that starts to travel leaves this list.
_NEVER = ((Bookmark, "saved link"), (Recording, "recording"), (Conversation, "chat"),
          (Contact, "contact"), (Goal, "goal"))


def _count(session: Session, model, *where) -> int:  # noqa: ANN001
    if hasattr(model, "deleted_at"):  # the bin is not missed
        where = (*where, model.deleted_at.is_(None))
    return session.scalar(select(func.count(model.id)).where(*where)) or 0


def _several(count: int, word: str) -> str:
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def said(session: Session, via: str) -> str:
    """The sentence, or "" when everything here travels. A folder never holds a private item; the network carries it."""
    with impersonate_workspace(session, ""):  # every space, as the sync itself
        parts = []
        if via == "folder":
            sealed = _count(session, Entry, Entry.is_private.is_(True)) + _count(session, Document, Document.is_private.is_(True))
            if sealed:
                parts.append(f"{_several(sealed, 'private item')} (never put in a folder)")
        if files := _count(session, Attachment, Attachment.entry_id.in_(select(Entry.id).where(Entry.is_private.is_(True)))):
            parts.append("1 file on a private note" if files == 1 else f"{files:,} files on private notes")
        parts += [_several(count, f"private {kind.name}") for kind in sync_kinds.KINDS if (count := sync_rows.staying(session, kind))]
        parts += [_several(count, word) for model, word in _NEVER if (count := _count(session, model))]
    if not parts:
        return ""
    words = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
    return f"Stayed on this computer: {words}."


def held(count: int, via: str, readable: bool) -> str:
    """Private changes the other computer has and this one could not take yet, with what lets them in."""
    if not count:
        return ""
    who = "1 change to a private item waits" if count == 1 else f"{count:,} changes to private items wait"
    if via == "network" and not readable:
        return f"{who}: pair again with both notebooks unlocked."
    return f"{who}: unlock private notes, then sync again."


def line(session: Session, state: dict) -> str:
    """Both sentences for the last sync `state` (`sync_pull.status`, or a folder run's counts) describes."""
    via = state.get("via") or "folder"
    both = (held(int(state.get("waiting") or 0), via, bool(state.get("private_readable"))), said(session, via))
    return " ".join(words for words in both if words)
