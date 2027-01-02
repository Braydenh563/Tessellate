"""The way out of the Library's bin: one thing, or everything in it at once with one Undo (L-general-10606).

`library_bin.py` lists what waits there. A deleted reading is not part of "everything": it is an older text of a file, and
putting it back takes the place of the text the file has now, so each goes back from its own menu."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import routes_contacts, routes_documents, routes_files, routes_goals, routes_recordings, routes_reminders
from tessellate.core import deps, file_bin, reading_bin, recordings
from tessellate.core.deps import get_session
from tessellate.core.one_change import let_others_write, lots, whole
from tessellate.entry import bin as other_bin
from tessellate.entry import bin_since, kept_bin, manager
from tessellate.repo import bookmarks, content
from tessellate.repo import documents as document_repo
from tessellate.repo import library as library_repo

router = APIRouter(tags=["library"])
logger = logging.getLogger("tessellate.library")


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


#: The files beside the rows, where a lot is cut in parts.
_FILES_TOO = "files"


class Lot(BaseModel):
    """What one press moved: ids by kind, and each file by its kind and its token in the bin, or its id out of it."""

    rows: dict[str, list[int]] = Field(default_factory=dict)
    files: list[tuple[str, str | int]] = Field(default_factory=list)
    #: How a restore left each thing (`entry/bin_since.py`), so its Undo leaves what was done since; empty from an older page.
    marks: dict[str, dict[str, str]] = Field(default_factory=dict)


class LotOut(BaseModel):
    """What moved, how many things that was, how many are still in the bin, and how many an Undo left for being changed since."""

    moved: Lot
    count: int
    left: int = 0
    kept: int = 0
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
    def act(some: Lot, moved: Lot) -> Lot:
        since = bin_since.changed(session, moved.rows, moved.files, moved.marks)  # written in between two lots
        done = _restore(session, some)
        both = _with(moved, done)
        done.marks = bin_since.marks(session, both.rows, both.files)
        for kind, ids in since.items():
            done.marks[kind] |= dict.fromkeys(map(str, ids), "")  # a print no row has: changed already
        return done

    return _out(session, _all_or_none(session, only or _held(session), act))


def _with(moved: Lot, done: Lot) -> Lot:
    rows = {kind: moved.rows.get(kind, []) + done.rows.get(kind, []) for kind in moved.rows | done.rows}
    return Lot(rows=rows, files=moved.files + done.files, marks=done.marks)


def _all_or_none(session: Session, lot: Lot, act: Callable[[Lot, Lot], Lot]) -> Lot:
    """One change for the whole lot. A large one goes in more than one (`one_change.lots`: the notes first, the files last),
    so that a save beside it is not refused. One that fails is undone, and what the ones before it moved is still answered,
    so it has its Undo. `act` is given the next part, and what has moved by then."""
    moved = Lot()
    for at, part in enumerate(lots({"note": lot.rows.get("note", [])} | lot.rows | {_FILES_TOO: lot.files})):
        if at:
            let_others_write()
        files = part.pop(_FILES_TOO, [])
        try:
            with whole(session):
                done = act(Lot(rows=part, files=files), moved)
        except Exception:
            if not _size(moved):
                raise
            logger.exception("moving everything in the bin stopped after %d", _size(moved))
            break
        moved = _with(moved, done)
    return moved


def _restore(session: Session, lot: Lot) -> Lot:
    notes = manager.move_many(session, lot.rows.get("note", []), back=True)
    moved = Lot(rows={"note": notes} if notes else {})
    for kind in INTO:
        back = [row_id for row_id in lot.rows.get(kind, []) if asked(content.restore, session, kind, row_id)]
        if back:
            moved.rows[kind] = back
    for kind, token in lot.files:
        found = asked(_FILES[kind][1], routes_files.RestoreBody(token=token), session=session) if kind in _FILES else None
        if found is not None:
            moved.files.append((kind, found["id"] if isinstance(found, dict) else found.id))
    return moved


@router.post("/bin/fill")
def fill(lot: Lot, session: Session = Depends(get_session)) -> LotOut:
    """The Undo of `restore_all`: these things into the bin again. A page's own sub-pages go with it, in one moment, so
    the parents go first. What a person did something with since stays, and is counted."""
    lot.rows["document"] = _parents_first(session, lot.rows.get("document", []))
    kept = 0

    def act(some: Lot, moved: Lot) -> Lot:
        nonlocal kept
        if not lot.marks:
            return _fill(session, some)
        #: Of all that is still out, so that what a changed thing is made of stays with it, and asked with the write held.
        out = {kind: [row_id for row_id in ids if row_id not in {*moved.rows.get(kind, ())}] for kind, ids in lot.rows.items()}
        rows, files, kept = bin_since.split(session, out, lot.files, lot.marks)
        go = {kind: {*ids} for kind, ids in rows.items()}
        return _fill(session, Lot(rows={kind: [row_id for row_id in ids if row_id in go.get(kind, ())] for kind, ids in some.rows.items()},
                                  files=[one for one in some.files if one in files]))

    return _out(session, _all_or_none(session, lot, act)).model_copy(update={"kept": kept})


def _fill(session: Session, lot: Lot) -> Lot:
    moved = Lot(rows={"note": manager.move_many(session, lot.rows.get("note", []), back=False)})
    for kind, into in INTO.items():
        ids = lot.rows.get(kind, [])
        moved.rows[kind] = [row_id for row_id in ids if asked(into, row_id, session=session) or content.in_bin(session, kind, row_id)]
    for kind, file_id in lot.files:
        gone = asked(_FILES[kind][0], int(file_id), session=session) if kind in _FILES else None
        if gone is not None:
            moved.files.append((kind, _token(gone)))
    return moved


def _held(session: Session) -> Lot:
    documents, reminders = other_bin.binned(session)
    rows = {"note": library_repo.binned_note_ids(session), "document": [d.id for d in documents], "reminder": [r.id for r in reminders],
            "recording": [r.id for r in recordings.binned(session)]}
    rows |= {kind: [row.id for row in kept_bin.binned(session, kind)] for kind in ("bookmark", "goal", "contact")}
    return Lot(rows=rows, files=[(held.kind, held.token) for held in file_bin.binned(session, deps.get_config().data_dir)])


def _parents_first(session: Session, ids: list[int]) -> list[int]:
    """A sub-page stamped apart from its page would stay behind when the page is restored on its own (D14)."""
    here = set(ids)
    parents = document_repo.pages_above(session)
    return sorted(ids, key=lambda row_id: parents.get(row_id) in here)


def _token(gone: object) -> str:
    """`delete_media` answers with a dict, `delete_file` with a response."""
    return (gone if isinstance(gone, dict) else json.loads(gone.body))["undo_token"]


def _out(session: Session, moved: Lot) -> LotOut:
    return LotOut(moved=moved, count=_size(moved), left=_size(_held(session)), readings=len(reading_bin.binned(session)))


def _size(lot: Lot) -> int:
    return sum(map(len, lot.rows.values())) + len(lot.files)
