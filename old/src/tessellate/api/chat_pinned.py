"""Notes pinned as AI context (L-chat-846): a small, hard-budgeted set every chat and agent turn carries until unpinned.

Three notes at most and `PINNED_NOTE_CHARS` each in the prompt (`librarian.note_for_prompt`), so the whole block is
under 1,500 characters. A private note (sealed, and kept out of the model by rule) and a binned one never ride; pinning
a private note is refused, and a pinned note made private drops out here rather than being unpinned behind the user's back.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.repo import notes as notes_repo

MAX_PINNED = 3


def entries(session: Session, have: set) -> list[Entry]:
    """The pinned notes that may ride a turn and are not already in it, oldest pin first by id."""
    return [entry for entry in notes_repo.pinned_context(session, MAX_PINNED) if entry.id not in have]


def refuse_if_unpinnable(session: Session, entry: Entry, body) -> None:  # noqa: ANN001
    """The 400 and 409 of turning a pin on; turning one off, or a save that leaves it alone, is never refused."""
    if not body.pinned_context or entry.pinned_context:
        return
    if entry.is_private:
        raise HTTPException(status_code=400, detail="A private note stays out of the AI, so it cannot be pinned as context.")
    if notes_repo.pinned_count(session) >= MAX_PINNED:
        raise HTTPException(status_code=409, detail=f"{MAX_PINNED} notes are already pinned as context. Unpin one first.")


def lead(session: Session, found, attached: list, as_of) -> set:  # noqa: ANN001
    """Put the pinned notes after the attached ones and ahead of the matches, so the notes budget cuts a match before
    it cuts one; returns their ids. Not in a recall of an earlier day, and a note the search found is read whole as a match."""
    held = entries(session, {e.id for e in found.entries}) if as_of is None else []
    found.entries = attached + held + found.entries[len(attached):]
    return {e.id for e in held}


def notes_for_prompt(session: Session) -> list[dict]:
    """The pinned notes as prompt notes, for a turn that is not about the notebook (L-chat-1462)."""
    return [{"id": e.id, "content": e.content or "", "pinned": True} for e in entries(session, set())]
