"""Which reminders, saved links, recordings and pictures stay on this computer for good (L-general-3191, 2026-12-22).

One on a private note or document is never sent (`sync_rows`). When that note is deleted for good the reminder is kept,
about nothing (`manager_purge`, `bin.purge_document`), and nothing in the row says any more that it was private: the
next sync would send its words. So it is marked before its note goes.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from tessellate.core.database import (
    DocumentBookmark,
    Entry,
    EntryBookmark,
    MediaUpload,
    Recording,
    Reminder,
)
from tessellate.core.database_models_more import StaysHome

_REMINDER, _LINK, _RECORDING, _PICTURE = "reminder", "bookmark", "recording", "media"  # the names `sync_kinds` gives them


def keep(session: Session, model: type, ids: list[int]) -> None:
    """Mark what hangs on the private ones of these notes or documents. Before anything is taken off them."""
    private = list(session.scalars(select(model.__table__.c.id).where(model.__table__.c.id.in_(ids), model.__table__.c.is_private.is_(True))))
    if not private:
        return
    of_note = model is Entry
    joined = EntryBookmark if of_note else DocumentBookmark
    # Through the tables: a binned reminder, or one of another space, counts too.
    reminders = Reminder.__table__.c
    hangs = ((_REMINDER, reminders.id, reminders.entry_id if of_note else reminders.document_id),
             (_LINK, joined.bookmark_id, joined.entry_id if of_note else joined.document_id))
    if of_note:
        recordings = Recording.__table__.c
        hangs = (*hangs, (_RECORDING, recordings.id, recordings.entry_id))
    for kind, row_id, owner in hangs:
        _mark(session, kind, session.scalars(select(row_id).where(owner.in_(private)).distinct()))


def keep_pictures(session: Session, filenames: set[str]) -> None:
    """Mark the Library files a private note showed, before that note goes: they are written back plain after it."""
    table = MediaUpload.__table__.c
    _mark(session, _PICTURE, session.scalars(select(table.id).where(table.filename.in_(filenames), table.in_private_note.is_(True))))


def _mark(session: Session, kind: str, ids: Iterable[int]) -> None:
    rows = [{"kind": kind, "row_id": i} for i in ids]
    if rows:
        session.execute(insert(StaysHome).on_conflict_do_nothing(), rows)


def of(session: Session, kind: str) -> set[int]:
    return set(session.scalars(select(StaysHome.row_id).where(StaysHome.kind == kind)))
