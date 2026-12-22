"""A document's bin across a sync (2026-12-22): moved to the bin on one computer it stayed live on the other, and one
binned or deleted for good where it had arrived came back at the second sync. Notes always did this right."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tessellate.core.database import Document, WhiteboardSketch
from tessellate.entry import manager
from tessellate.entry.bin import including_binned, purge_document
from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import document


def docs(book: Notebook) -> list[tuple[str, bool]]:
    book.session.expire_all()
    with including_binned(book.session):
        return [(d.title, d.deleted_at is not None) for d in book.session.scalars(select(Document))]


def to_bin(book: Notebook, minute: int | None = 5) -> None:
    doc = book.session.scalars(select(Document)).one()
    doc.deleted_at = _at(minute)
    doc.updated_at = _at(minute)
    book.session.commit()


@pytest.mark.parametrize("on_the_first", [True, False])
def test_the_bin_reaches_the_other_computer_and_so_does_the_way_back(pair, on_the_first):  # noqa: F811
    a, b, pull, _ = pair
    document(a, "Lease", 1)
    pull(b)
    here = a if on_the_first else b
    to_bin(here)
    for _ in range(3):
        pull(b), pull(a)
        assert docs(a) == docs(b) == [("Lease", True)]
    with including_binned(b.session):
        doc = b.session.scalars(select(Document)).one()
        doc.deleted_at, doc.updated_at = None, _at(9)
        b.session.commit()
    pull(a), pull(b)
    assert docs(a) == docs(b) == [("Lease", False)]


def test_one_deleted_for_good_does_not_come_back(pair):  # noqa: F811
    a, b, pull, _ = pair
    document(a, "Lease", 1)
    pull(b)
    purge_document(b.session, b.session.scalars(select(Document)).one())
    b.session.commit()
    for _ in range(3):
        pull(b), pull(a)
    assert docs(b) == [] and docs(a) == [("Lease", False)]


def test_the_bin_travels_through_a_folder_too(two):  # noqa: F811
    a, b, folder = two
    document(a, "Lease", 1)
    settle(a, b, folder)
    to_bin(b)
    settle(a, b, folder)
    settle(a, b, folder)
    assert docs(a) == docs(b) == [("Lease", True)]


def test_a_drawing_rubbed_out_stays_out_when_the_other_computer_has_not_synced_yet(pair):  # noqa: F811
    a, b, pull, _ = pair
    board = manager.create_entry(a.session, "Plan")
    board.is_board = True
    a.session.add(WhiteboardSketch(board_id=board.id, data='{"path": "M0 0"}', updated_at=_at(2)))
    a.stamp(board, 1)
    pull(b)
    b.session.delete(b.session.scalars(select(WhiteboardSketch)).one())
    b.session.commit()
    for _ in range(3):
        pull(b)
    assert b.session.scalars(select(WhiteboardSketch)).all() == []
