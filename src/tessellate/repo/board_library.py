"""The board library's reads and writes and the whiteboard stacking reads behind its routes (L-world-class-820, 907).

Every function answers the rows `api/routes_board_library.py` shapes into
cards or places on a board. See `repo/__init__.py` for the rules every
repository keeps.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import undo_bin
from tessellate.core.database import (
    BoardLibrary,
    BoardLibraryItem,
    BoardLibraryMark,
    Entry,
    MediaUpload,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
)


def yours(session: Session) -> BoardLibrary | None:
    return session.scalar(select(BoardLibrary).where(BoardLibrary.kind == "yours").order_by(BoardLibrary.id))


def libraries(session: Session) -> list[BoardLibrary]:
    return list(session.scalars(select(BoardLibrary).order_by(BoardLibrary.sort, BoardLibrary.id)).all())


def next_sort(session: Session) -> int:
    return 1 + (session.scalar(select(BoardLibrary.sort).order_by(BoardLibrary.sort.desc())) or 0)


def items(
    session: Session, kind: str | None, library_id: int | None, favourites: bool, deleted: bool, snippet_kind: str
) -> list[BoardLibraryItem]:
    query = select(BoardLibraryItem)
    query = query.where(BoardLibraryItem.deleted_at.is_not(None) if deleted else BoardLibraryItem.deleted_at.is_(None))
    query = query.where(BoardLibraryItem.kind == kind if kind else BoardLibraryItem.kind != snippet_kind)
    if library_id:
        query = query.where(BoardLibraryItem.library_id == library_id)
    if favourites:
        query = query.where(BoardLibraryItem.favourite.is_(True))
    return list(session.scalars(query.order_by(BoardLibraryItem.updated_at.desc(), BoardLibraryItem.id.desc())).all())


def marks(session: Session) -> list[BoardLibraryMark]:
    return list(session.scalars(select(BoardLibraryMark)).all())


def held_items(session: Session, library_id: int) -> list[BoardLibraryItem]:
    return list(session.scalars(select(BoardLibraryItem).where(BoardLibraryItem.library_id == library_id)).all())


def live_items(session: Session, library_id: int, snippet_kind: str) -> list[BoardLibraryItem]:
    return list(
        session.scalars(
            select(BoardLibraryItem).where(
                BoardLibraryItem.library_id == library_id,
                BoardLibraryItem.deleted_at.is_(None),
                BoardLibraryItem.kind != snippet_kind,
            )
        ).all()
    )


def media_filenames(session: Session) -> list[str]:
    return list(session.scalars(select(MediaUpload.filename)).all())


def has_board_root(session: Session, board_id: int, kinds: set[str]) -> bool:
    """True when the map board holds a top-level object of one of `kinds`."""
    found = session.scalar(
        select(WhiteboardObject.id)
        .where(
            WhiteboardObject.board_id == board_id,
            WhiteboardObject.parent_id.is_(None),
            WhiteboardObject.kind.in_(kinds),
        )
        .limit(1)
    )
    return found is not None


def band_tops(session: Session, board_id: int | None, skip_sketches: set, skip_objects: set):
    """(highest sketch z, highest node z, the other objects) on the board,
    leaving out the rows just placed."""
    here = (lambda col: col.is_(None)) if board_id is None else (lambda col: col == board_id)
    sketch_top = session.scalar(
        select(func.max(WhiteboardSketch.z)).where(here(WhiteboardSketch.board_id), WhiteboardSketch.id.not_in(skip_sketches))
    )
    note_top = session.scalar(select(func.max(WhiteboardNode.z)).where(here(WhiteboardNode.board_id)))
    others = session.scalars(
        select(WhiteboardObject).where(here(WhiteboardObject.board_id), WhiteboardObject.id.not_in(skip_objects))
    ).all()
    return sketch_top, note_top, others


def snippets(session: Session, snippet_kind: str) -> list[BoardLibraryItem]:
    """The person's live code snippets, newest first."""
    return list(
        session.scalars(
            select(BoardLibraryItem)
            .where(BoardLibraryItem.kind == snippet_kind, BoardLibraryItem.deleted_at.is_(None))
            .order_by(BoardLibraryItem.updated_at.desc(), BoardLibraryItem.id.desc())
        ).all()
    )


def find_library(session: Session, library_id: int) -> BoardLibrary | None:
    return session.get(BoardLibrary, library_id)


def find_item(session: Session, item_id: int) -> BoardLibraryItem | None:
    return session.get(BoardLibraryItem, item_id)


def find_entry(session: Session, entry_id: int) -> Entry | None:
    """The board's note row (a board is an `Entry` with `is_board`)."""
    return session.get(Entry, entry_id)


def find_object(session: Session, object_id: int) -> WhiteboardObject | None:
    return session.get(WhiteboardObject, object_id)


def add_row(session: Session, row: Any) -> Any:
    """Add a row the route just built (a placed shape, a new board) and flush for its id."""
    session.add(row)
    session.flush()
    return row


def create_library(session: Session, name: str, kind: str, sort: int) -> BoardLibrary:
    return add_row(session, BoardLibrary(name=name, kind=kind, sort=sort))


def create_item(
    session: Session, library_id: int, kind: str, name: str, tags: list, payload: dict, *, flush: bool = True
) -> BoardLibraryItem:
    """A new item at version 1, unfavourited and unused; `flush=False` for a long import."""
    row = BoardLibraryItem(
        library_id=library_id, kind=kind, name=name, tags=tags, payload=payload, favourite=False, use_count=0, version=1
    )
    session.add(row)
    if flush:
        session.flush()
    return row


def set_mark_favourite(session: Session, key: str, favourite: bool) -> BoardLibraryMark:
    """A built-in entry starred or unstarred (the mark row is made on first use)."""
    mark = session.get(BoardLibraryMark, key) or BoardLibraryMark(key=key, favourite=False, use_count=0)
    mark.favourite = favourite
    session.add(mark)
    return mark


def use_mark(session: Session, key: str, now: datetime) -> BoardLibraryMark:
    """A built-in entry placed: its use count up one and its last-used stamp `now`."""
    mark = session.get(BoardLibraryMark, key) or BoardLibraryMark(key=key, favourite=False, use_count=0)
    mark.use_count = (mark.use_count or 0) + 1
    mark.last_used_at = now
    session.add(mark)
    return mark


def remove_library(
    session: Session, library: BoardLibrary, held: list[BoardLibraryItem], with_items: bool, keep_in: BoardLibrary | None
) -> int:
    """Delete `library`; its `held` items go with it, or move to `keep_in`. Answers how many moved."""
    moved = 0
    if with_items:
        for item in held:
            session.delete(item)
        session.flush()  # the items go before the library they point at
    else:
        for item in held:
            item.library_id = keep_in.id
            moved += 1
    session.flush()
    session.delete(library)
    return moved


def restore_library(session: Session, saved: dict) -> BoardLibrary:
    """Undo of `remove_library`: the saved library, and its items if they went with it, back."""
    data = saved["library"]
    library = undo_bin.row_from(BoardLibrary, data, keep_id=session.get(BoardLibrary, data["id"]) is None)
    add_row(session, library)
    for item in saved["items"]:
        existing = session.get(BoardLibraryItem, item["id"])
        if existing is not None:
            existing.library_id = library.id
        elif saved["with_items"]:
            session.add(undo_bin.row_from(BoardLibraryItem, {**item, "library_id": library.id}))
    return library
