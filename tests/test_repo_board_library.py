"""The board library repository's writes, against a real session (L-world-class-907).

`test_board_library.py` holds the routes unchanged; these hold the repository's
contract: each write flushes (the caller gets an id) and none commits.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from tessellate.core import undo_bin
from tessellate.core.database import (
    BoardLibrary,
    BoardLibraryItem,
    BoardLibraryMark,
    Entry,
    WhiteboardObject,
    WhiteboardSketch,
)
from tessellate.repo import board_library as repo

NOW = datetime(2026, 8, 1, 12, 0)


def _library(session, name="Mine", kind="custom", sort=1) -> BoardLibrary:
    return repo.create_library(session, name, kind, sort)


def test_create_library_and_item_flush_for_an_id_and_leave_the_commit_to_the_caller(session):
    library = _library(session)
    item = repo.create_item(session, library.id, "shape", "Arrow", ["a"], {"k": 1})
    assert library.id and item.id
    assert (item.version, item.use_count, item.favourite) == (1, 0, False)
    assert repo.find_library(session, library.id) is library and repo.find_item(session, item.id) is item
    session.rollback()
    assert repo.find_library(session, library.id) is None, "the repository must not have committed"


def test_create_item_without_flush_waits_for_the_caller(session):
    library = _library(session)
    item = repo.create_item(session, library.id, "shape", "Box", [], {}, flush=False)
    assert item.id is None
    session.flush()
    assert item.id is not None


def test_marks_are_made_on_first_use_and_count_uses_on_a_fixed_clock(session):
    mark = repo.set_mark_favourite(session, "set/arrow", True)
    assert mark.favourite is True and mark.use_count == 0
    used = repo.use_mark(session, "set/arrow", NOW)
    assert used is mark and used.use_count == 1 and used.last_used_at == NOW and used.favourite is True
    fresh = repo.use_mark(session, "set/new", NOW)
    session.flush()
    assert (fresh.use_count, fresh.favourite) == (1, False)
    assert {m.key for m in session.scalars(select(BoardLibraryMark))} == {"set/arrow", "set/new"}


def test_remove_library_moves_its_items_or_takes_them_along(session):
    yours = _library(session, "Yours", "yours", 0)
    a, b = _library(session, "A"), _library(session, "B")
    keep = repo.create_item(session, a.id, "shape", "k", [], {})
    gone = repo.create_item(session, b.id, "shape", "g", [], {})
    assert repo.remove_library(session, a, repo.held_items(session, a.id), False, yours) == 1
    session.flush()
    assert keep.library_id == yours.id and repo.find_library(session, a.id) is None
    assert repo.remove_library(session, b, repo.held_items(session, b.id), True, None) == 0
    session.flush()
    assert repo.find_item(session, gone.id) is None and repo.find_library(session, b.id) is None


def test_restore_library_brings_back_the_library_and_the_items_that_went_with_it(session):
    library = _library(session, "Imported", "imported", 3)
    item = repo.create_item(session, library.id, "shape", "x", ["t"], {"p": 1})
    saved = {
        "library": undo_bin.row_dict(library),
        "with_items": True,
        "items": [undo_bin.row_dict(i) for i in repo.held_items(session, library.id)],
    }
    repo.remove_library(session, library, repo.held_items(session, library.id), True, None)
    session.flush()
    back = repo.restore_library(session, saved)
    session.flush()
    assert back.id == library.id and back.name == "Imported"
    restored = repo.find_item(session, item.id)
    assert restored is not None and restored.library_id == back.id and restored.payload == {"p": 1}


def test_restore_library_without_items_leaves_the_moved_ones_where_they_are(session):
    yours = _library(session, "Yours", "yours", 0)
    library = _library(session, "Gone", "custom", 2)
    item = repo.create_item(session, library.id, "shape", "x", [], {})
    saved = {
        "library": undo_bin.row_dict(library),
        "with_items": False,
        "items": [undo_bin.row_dict(i) for i in repo.held_items(session, library.id)],
    }
    repo.remove_library(session, library, repo.held_items(session, library.id), False, yours)
    session.flush()
    back = repo.restore_library(session, saved)
    session.flush()
    assert repo.find_item(session, item.id).library_id == back.id


def test_add_row_and_the_finders_serve_the_placement_routes(session):
    board = repo.add_row(session, Entry(content="# B", is_board=True))
    obj = repo.add_row(session, WhiteboardObject(board_id=board.id, kind="text", data="{}", x=0, y=0, z=1))
    sketch = repo.add_row(session, WhiteboardSketch(board_id=board.id, data="{}", x=0, y=0, z=1))
    assert board.id and obj.id and sketch.id
    assert repo.find_entry(session, board.id) is board and repo.find_object(session, obj.id) is obj
    assert repo.find_entry(session, 10**6) is None and repo.find_object(session, 10**6) is None
    assert session.get(BoardLibraryItem, 10**6) is None
