"""A model's edit that waits on a card, locked to the text it was asked over (L-general-3832).

`edit_note` and `edit_document` replace the whole text, so a card pressed an hour
later put back everything written since. The parked call carries the text's
`base_hash`, as an act's card does (`act_steps.locked_edit`), and the press is
refused while the text is neither that one nor the one the page last showed."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai.act_steps import text_hash

#: The tools that replace a whole text, and the argument that names what they edit.
WHOLE_TEXT = {"edit_document": "document_id", "edit_note": "note_id"}

STALE = "stale_edit"
SAID = {
    "edit_note": "This note was changed after Atlas prepared this edit, so nothing was written.",
    "edit_document": "This document was changed after Atlas prepared this edit, so nothing was written.",
}


def _current(session: Session, name: str, arguments: dict) -> str | None:
    """The hash of the text this call would replace; None when it replaces none, or it is not there."""
    from tessellate.repo import documents as documents_repo
    from tessellate.repo import notes as notes_repo

    if name not in WHOLE_TEXT or not isinstance(arguments.get("content"), str):
        return None
    find = documents_repo.find if name == "edit_document" else notes_repo.find
    try:
        target = find(session, int(arguments.get(WHOLE_TEXT[name]) or 0))
    except (TypeError, ValueError):
        return None
    return None if target is None else text_hash(target.content)


def locked(session: Session, name: str, arguments: dict) -> dict:
    """The call as it is parked: with the hash of the text as it is now, never one the model sent."""
    now = _current(session, name, arguments)
    return arguments if now is None else {**arguments, "base_hash": now}


def stale(session: Session, name: str, arguments: dict, shown: str | None = None) -> bool:
    """Whether the text is no longer the one the person was shown: `shown` (the hash the page drew the
    changes against) when it says, else the one the call was parked with."""
    seen = shown or arguments.get("base_hash")
    now = _current(session, name, arguments)
    return bool(seen) and now is not None and now != seen
