"""What a contact, a goal and a chat name beside their own words (L-general-3191): each thing by its sid, and back.

A private thing is never named, and what is not here is left out. Links of this computer's own that the other one was
never told of (a private note on a goal's step) stay when its version lands."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from tessellate.core.database import (
    Attachment,
    Conversation,
    Document,
    Entry,
    MediaUpload,
    Reminder,
)
from tessellate.entry.sync_segments import _find, note_sid

_MODELS: dict[str, type] = {"document": Document, "board": Entry, "file": Attachment, "media": MediaUpload,
                            "conversation": Conversation, "reminder": Reminder, "note": Entry}
#: A board is a note with a canvas, and has a note's sid.
_ENTRIES = ("note", "board")


def _private(session: Session, kind: str, row: Any) -> bool:
    if kind == "media":
        return bool(row.in_private_note)
    on = session.get(Entry, row.entry_id) if kind in ("reminder", "file") and row.entry_id is not None else row
    return bool(getattr(on, "is_private", False))


def sid(session: Session, names: Any, kind: str, local: object) -> str | None:
    """How the other computer knows it; None for one that is private, or gone."""
    row = session.get(_MODELS[kind], local) if type(local) is int else None
    if row is None or _private(session, kind, row):
        return None
    return note_sid(row, names.device) if kind in _ENTRIES else names.of(kind, row.id)


def local(session: Session, names: Any, kind: str, value: object) -> int | None:
    """Its number here; None when it is not here, or is private here."""
    if not isinstance(value, str) or not value:
        return None
    if kind in _ENTRIES:
        row = _find(session, names.device, value)
    else:
        found = names.local(kind, value)
        row = session.get(_MODELS[kind], found) if found is not None else None
    return row.id if row is not None and not _private(session, kind, row) else None


def sids(session: Session, names: Any, kind: str, ids: Any) -> list[str]:
    return [s for s in (sid(session, names, kind, i) for i in ids) if s]


def locals_(session: Session, names: Any, kind: str, values: object, most: int) -> list[int]:
    found = [local(session, names, kind, v) for v in (values if isinstance(values, list) else [])[:most]]
    return list(dict.fromkeys(i for i in found if i is not None))


def untold(session: Session, names: Any, kind: str, ids: Any) -> list[int]:
    """The ones the other computer was never told of."""
    return [i for i in ids if i is not None and sid(session, names, kind, i) is None]
