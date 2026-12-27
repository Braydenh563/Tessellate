"""The way out of the Library's bin: one thing, or everything in it at once with one Undo (L-general-10606).

`library_bin.py` lists what waits there. A deleted reading is not part of "everything": it is an older text of a file, and
putting it back takes the place of the text the file has now, so each goes back from its own menu."""

from __future__ import annotations

import json
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.api import routes_contacts, routes_documents, routes_files, routes_goals, routes_recordings, routes_reminders
from tessellate.core import deps, file_bin, reading_bin, recordings
from tessellate.core.database import Document
from tessellate.core.deps import get_session
from tessellate.entry import bin as other_bin
from tessellate.entry import kept_bin, manager
from tessellate.repo import bookmarks, content
from tessellate.repo import library as library_repo

router = APIRouter(tags=["library"])


def _bin_bookmark(row_id: int, session: Session) -> dict:
    bookmarks.delete(session, row_id)
    session.commit()
    return {"deleted": row_id}


#: How one of each kind goes into the bin. Notes have `manager.move_many`, which writes many at once.
INTO: dict[str, Callable] = {
    "document": routes_documents.delete_document,
    "recording": routes_recordings.bin_recording,
    "bookmark": _bin_bookmark,
    "reminder": routes_reminders.delete_reminder,
    "goal": routes_goals.delete_goal,
    "contact": routes_contacts.delete_contact,
}
#: And a file: `{kind of stash: (into the bin, out of it)}`.
_FILES: dict[str, tuple[Callable, Callable]] = {
    "media": (routes_files.delete_media, routes_files.restore_media),
    "attachment": (routes_files.delete_file, routes_files.restore_file),
}


def asked(route: Callable, *args: object, **kwargs: object) -> object | None:
    """A route's own act on one thing; None for one that is gone, or where it was going already."""
    try:
        return route(*args, **kwargs)
    except HTTPException:
        return None


class Lot(BaseModel):
    """What one press moved: ids by kind, and each file by its kind and its token in the bin, or its id out of it."""

    rows: dict[str, list[int]] = Field(default_factory=dict)
    files: list[tuple[str, str | int]] = Field(default_factory=list)


class LotOut(BaseModel):
    """What moved, how many things that was, and how many are still in the bin."""

    moved: Lot
    count: int
    left: int = 0
    readings: int = 0


@router.post("/bin/{kind}/{item_id}/restore")
def restore_from_bin(kind: str, item_id: int, session: Session = Depends(get_session)) -> dict:
    """The Library bin's one Restore (audit 1031 row 2a): every kind the bin
    lists comes back through `repo/content.restore`, so a new kind is an
    adapter row, not a route here and a branch in `binRoutes`. `restored` is
    False for a row that was already live."""
    row, restored = content.restore(session, kind, item_id)
    session.commit()
    return {"kind": kind, "id": row.id, "restored": restored}


@router.get("/bin")
def held(session: Session = Depends(get_session)) -> Lot:
    """The id of everything in the bin, past the page the Library lists: what this device kept of each goes with it when
    the bin is emptied."""
    return _held(session)


@router.post("/bin/restore-all")
def restore_all(only: Lot | None = None, session: Session = Depends(get_session)) -> LotOut:
    """Everything in the bin this page can see, or `only` what an Undo put back in. Notes first: a file of one goes back
    only to a note that is there."""
    lot = only or _held(session)
    notes = manager.move_many(session, lot.rows.get("note", []), back=True)
    moved = Lot(rows={"note": notes} if notes else {})
    for kind in INTO:
        back = [row_id for row_id in lot.rows.get(kind, []) if asked(content.restore, session, kind, row_id)]
        session.commit()
        if back:
            moved.rows[kind] = back
    for kind, token in lot.files:
        found = asked(_FILES[kind][1], routes_files.RestoreBody(token=token), session=session) if kind in _FILES else None
        if found is not None:
            moved.files.append((kind, found["id"] if isinstance(found, dict) else found.id))
    return _out(session, moved)


@router.post("/bin/fill")
def fill(lot: Lot, session: Session = Depends(get_session)) -> LotOut:
    """The Undo of `restore_all`: these things into the bin again. A page's own sub-pages go with it, in one moment, so
    the parents go first."""
    moved = Lot(rows={"note": manager.move_many(session, lot.rows.get("note", []), back=False)})
    for kind, into in INTO.items():
        ids = lot.rows.get(kind, [])
        if kind == "document":
            ids = _parents_first(session, ids)
        moved.rows[kind] = [row_id for row_id in ids if asked(into, row_id, session=session) or content.in_bin(session, kind, row_id)]
    for kind, file_id in lot.files:
        gone = asked(_FILES[kind][0], int(file_id), session=session) if kind in _FILES else None
        if gone is not None:
            moved.files.append((kind, _token(gone)))
    return _out(session, moved)


def _held(session: Session) -> Lot:
    documents, reminders = other_bin.binned(session)
    rows = {"note": library_repo.binned_note_ids(session), "document": [d.id for d in documents], "reminder": [r.id for r in reminders],
            "recording": [r.id for r in recordings.binned(session)]}
    rows |= {kind: [row.id for row in kept_bin.binned(session, kind)] for kind in ("bookmark", "goal", "contact")}
    return Lot(rows=rows, files=[(held.kind, held.token) for held in file_bin.binned(session, deps.get_config().data_dir)])


def _parents_first(session: Session, ids: list[int]) -> list[int]:
    """A sub-page stamped apart from its page would stay behind when the page is restored on its own (D14)."""
    here = set(ids)
    parents = dict(session.execute(select(Document.id, Document.parent_id)).tuples().all())
    return sorted(ids, key=lambda row_id: parents.get(row_id) in here)


def _token(gone: object) -> str:
    """`delete_media` answers with a dict, `delete_file` with a response."""
    return (gone if isinstance(gone, dict) else json.loads(gone.body))["undo_token"]


def _out(session: Session, moved: Lot) -> LotOut:
    return LotOut(moved=moved, count=_size(moved), left=_size(_held(session)), readings=len(reading_bin.binned(session)))


def _size(lot: Lot) -> int:
    return sum(map(len, lot.rows.values())) + len(lot.files)
