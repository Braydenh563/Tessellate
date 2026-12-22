"""A note the person moved teaches Capture where notes like it go (ai/adapt_capture.py).

`manager.update_entry` calls this only when its caller says `by_person`: the agent's tools, a Tidy run nobody pressed
and every Undo come through there too, and none of them is the person's habit.
"""

from __future__ import annotations

import importlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, Space


def is_sealed(session: Session, entry: Entry) -> bool:
    """A private note, or a note in a private space (asked of the Space table: `private_space` imports back, cycle lint)."""
    return bool(entry.is_private) or bool(
        entry.workspace_id and session.scalar(select(Space.is_private).where(Space.id == entry.workspace_id))
    )


def taught(session: Session, entry: Entry, category: str) -> None:
    """The person put this note in `category`: notes like it are guessed there (never from a private one)."""
    if not is_sealed(session, entry):
        importlib.import_module("tessellate.ai.adapt_capture").learn_move(category)


def untaught(session: Session, tags: set[str]) -> None:
    """Notes with these tags were deleted for good: a tag no note has any more is forgotten, so its name does not
    stay readable in the data folder (`adapt/capture.json`)."""
    if not tags:
        return
    #: By name: `repo.tags` imports the manager, which imports this file.
    gone = tags - set(importlib.import_module("tessellate.repo.tags").counts(session))
    if gone:
        importlib.import_module("tessellate.ai.adapt_capture").forget_deleted_tags(gone)


def taught_by(session: Session, moved: list[dict], name_of) -> None:  # noqa: ANN001
    """`taught` for each row of an applied Tidy move, filed where it now is (`name_of` is the
    manager's, passed in: it imports this file)."""
    for item in moved:
        entry = session.get(Entry, item["id"])
        taught(session, entry, name_of(session, entry))
