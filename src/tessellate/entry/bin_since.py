"""What a person did with what Restore all brought back, before its Undo fills the Bin again: that stays, and what it is
made of with it (the check an import's Undo makes: `entry/touched.py`, `repo/imports.staying`)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import media_gc
from tessellate.core.database import Attachment
from tessellate.entry import touched
from tessellate.repo import imports

#: The Bin's word for each kind, and the check's.
_KINDS = {"note": "notes", "document": "documents", "recording": "recordings", "bookmark": "bookmarks", "reminder": "reminders",
          "goal": "goals", "contact": "contacts"}
#: Where each file was shown, beside the marks.
_SHOWN = "shown"
_FILES = {"media": "media", "attachment": "attachments"}

Rows = dict[str, list[int]]
Files = list[tuple[str, str | int]]


def _ids(rows: Rows, files: Files) -> Rows:
    ids = {plural: list(rows.get(kind, [])) for kind, plural in _KINDS.items()}
    return ids | {plural: [int(file_id) for of, file_id in files if of == kind] for kind, plural in _FILES.items()}


def marks(session: Session, rows: Rows, files: Files) -> dict[str, dict[str, str]]:
    """How the restore left each thing, for its Undo to compare."""
    ids = _ids(rows, files)
    left = {kind: said for kind, said in touched.marks(session, ids).items() if said}
    shown = {str(file_id): " ".join(sorted(places)) for file_id, places in _shown_in(session, ids["media"]).items()}
    return left | ({_SHOWN: shown} if shown else {})


def changed(session: Session, rows: Rows, files: Files, before: dict[str, dict[str, str]]) -> dict[str, set[int]]:
    """Which of these a person has done something with since `before` was written down."""
    return {kind: ids for kind, ids in touched.since(session, _ids(rows, files), before).items() if ids}


def split(session: Session, rows: Rows, files: Files, before: dict[str, dict[str, str]]) -> tuple[Rows, Files, int]:
    """What may go into the bin again, and how many things stay for having been changed."""
    ids = _ids(rows, files)
    changed = touched.since(session, ids, before)
    places = _shown_in(session, ids["media"])
    #: A picture put somewhere since is in use: a note that was here all the while would show a hole.
    changed["media"] |= {file_id for file_id, now in places.items() if now - set(before.get(_SHOWN, {}).get(str(file_id), "").split())}
    if not any(changed.values()):
        return rows, files, 0
    stay = imports.staying(session, ids, changed)
    stay["attachments"] |= set(session.scalars(select(Attachment.id).where(Attachment.id.in_(ids["attachments"]), Attachment.entry_id.in_(stay["notes"]))))
    held = {f"{kind}:{row_id}" for kind, of in (("note", "notes"), ("board", "notes"), ("document", "documents")) for row_id in stay[of]}
    stay["media"] |= {file_id for file_id, now in places.items() if now & held}
    go = {kind: [row_id for row_id in some if row_id not in stay[_KINDS[kind]]] for kind, some in rows.items() if kind in _KINDS}
    return go, [(kind, file_id) for kind, file_id in files if int(file_id) not in stay[_FILES[kind]]], sum(map(len, changed.values()))


def _shown_in(session: Session, media: list[int]) -> dict[int, set[str]]:
    """The places each file is shown in."""
    if not media:
        return {}
    used, _ = media_gc.usage_map(session)
    return {row.id: {f"{place['kind']}:{place['id']}" for place in used.get(row.filename, ())} for row in imports.by_id(session, "media", media)}
