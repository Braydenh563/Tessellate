"""A document's bin across a sync (2026-12-22): moved to the bin on one computer it stayed live on the other, and one
binned or deleted for good where it had arrived came back at the second sync. Notes always did this right."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tessellate.api import routes_documents
from tessellate.core import sync_state
from tessellate.core.database import Document, WhiteboardSketch
from tessellate.entry import folder_sync, manager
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


def words(book: Notebook) -> str:
    book.session.expire_all()
    return book.session.scalars(select(Document)).one().title


def rename(book: Notebook, title: str, minute: int) -> None:
    doc = book.session.scalars(select(Document)).one()
    doc.title, doc.updated_at = title, _at(minute)
    book.session.commit()


@pytest.mark.parametrize("back", [30, 2])  # and with that computer's clock behind
def test_a_name_put_back_on_the_other_computer_comes_back_too(pair, back):  # noqa: F811
    a, b, pull, _ = pair
    document(a, "Lease", 1)
    pull(b), pull(a)
    rename(b, "Lease old", 20)
    pull(a)
    rename(a, "Lease", back)
    for _ in range(3):
        pull(b), pull(a)
    assert words(a) == words(b) == "Lease"


def test_restored_on_the_other_computer_it_leaves_the_bin_here(pair):  # noqa: F811
    """The app's own bin and restore, which change no time."""
    a, b, pull, _ = pair
    document(a, "Lease", 1)
    pull(b), pull(a)
    for _ in range(2):
        routes_documents.delete_document(b.session.scalars(select(Document)).one().id, b.session)
        pull(a)
        assert docs(a) == [("Lease", True)]
        with including_binned(a.session):
            doc = a.session.scalars(select(Document)).one()
        routes_documents.restore_document(doc.id, a.session)
        for _ in range(2):
            pull(b), pull(a)
        assert docs(a) == docs(b) == [("Lease", False)]


def test_one_lost_to_a_restored_backup_comes_again(pair):  # noqa: F811
    a, b, pull, _ = pair
    document(a, "Lease", 1)
    pull(b), pull(b)
    b.session.delete(b.session.scalars(select(Document)).one())
    b.session.commit()
    sync_state.restored(b.dir)
    pull(b)
    assert docs(b) == [("Lease", False)]


def test_hashes_agreed_by_an_older_version_still_hold(pair):  # noqa: F811
    a, b, pull, _ = pair
    document(a, "Lease", 1)
    pull(b), pull(b)
    kept = sync_state.peer(b.dir, a.device)["synced"]
    sync_state.save_peer(b.dir, a.device, synced={k: was["hash"] for k, was in kept.items()})
    purge_document(b.session, b.session.scalars(select(Document)).one())
    b.session.commit()
    pull(b), pull(b)
    assert docs(b) == []


def test_a_private_document_the_folder_holds_back_is_listed_without_its_time(two):  # noqa: F811
    a, _, _ = two
    doc = document(a, "Will", 1)
    doc.is_private = True
    a.session.commit()
    listed, _found = folder_sync.extras(a.session, a.dir, a.device, set())
    assert listed["items"] == [{"kind": "document", "sid": f"{a.device}:{doc.id}", "hash": ""}]
