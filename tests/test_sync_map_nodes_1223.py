"""A map's node stands for the same thing on both computers, whatever its number is there (L-general-5405)."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from tests.test_sync_bookmarks_1222 import save
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_extras import _attach
from tests.test_sync_segments import _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import note
from tessellate.core.database import Attachment, Bookmark, Document, Entry, WhiteboardObject
from tessellate.entry import sync_extras
from tessellate.entry.manager_private import set_private

MODELS = {"note": Entry, "document": Document, "file": Attachment, "link": Bookmark}


def make(book, kind: str, name: str):  # noqa: ANN001
    """A thing of this kind called `name`, and what a node of a map says it stands for."""
    if kind == "note":
        return note(book, name, 1)
    if kind == "link":
        return save(book, name)
    if kind == "file":
        return _attach(book, note(book, f"about {name}", 1), name, name.encode())
    row = Document(title=name, content=name, created_at=_at(1), updated_at=_at(1))
    book.session.add(row)
    book.session.commit()
    return row


def named(row) -> str:  # noqa: ANN001
    return next(getattr(row, k) for k in ("filename", "title", "content") if getattr(row, k, None)).lower()


def a_map(book, kind: str, ref: int, minute: int = 2) -> Entry:  # noqa: ANN001
    board = Entry(content="Trip map", is_board=True, updated_at=_at(minute))
    book.session.add(board)
    book.session.flush()
    book.session.add(WhiteboardObject(board_id=board.id, kind=kind, data=json.dumps({"ref_id": ref, "color": "red"}), updated_at=_at(minute)))
    book.session.commit()
    return board


def stands_for(book) -> str | None:  # noqa: ANN001
    """What the map's node points at here."""
    book.session.expire_all()
    [row] = book.session.scalars(select(WhiteboardObject)).all()
    data = json.loads(row.data)
    assert data["color"] == "red"
    return named(book.session.get(MODELS[row.kind], data["ref_id"])) if "ref_id" in data else None


@pytest.mark.parametrize("kind", list(MODELS))
def test_a_node_points_at_the_same_thing_on_both_computers(pair, kind):  # noqa: F811
    a, b, pull, _ = pair
    make(b, kind, "decoy"), make(b, kind, "second decoy")  # the numbers differ
    a_map(a, kind, make(a, kind, "tickets").id)
    assert pull(b)["error"] == "" and stands_for(b) == "tickets"
    assert pull(a)["error"] == "" and stands_for(a) == "tickets"
    for book in (a, b, a):
        assert pull(book)["applied"] == 0
    assert stands_for(a) == stands_for(b) == "tickets"
    lines = [{x["sid"]: x["hash"] for x in sync_extras.lines(k.session, k.dir, k.device) if x["kind"] == "board"} for k in (a, b)]
    assert lines[0] == lines[1]


def test_one_that_never_comes_points_at_nothing_and_goes_back_whole(pair):  # noqa: F811
    a, b, pull, _ = pair
    make(b, "document", "decoy")
    kept = make(a, "document", "tickets")
    kept.is_private = False
    a_map(a, "document", kept.id + 7)  # gone there
    pull(b)
    assert stands_for(b) is None
    pull(a), pull(b)
    assert pull(a)["applied"] == 0 and pull(b)["applied"] == 0
    [row] = b.session.scalars(select(WhiteboardObject)).all()
    row.x, row.updated_at = 44, _at(9)
    b.session.commit()
    pull(a)
    a.session.expire_all()
    [back] = a.session.scalars(select(WhiteboardObject)).all()
    assert back.x == 44 and json.loads(back.data)["ref_sid"] == f"{a.device}:{kept.id + 7}"


def test_a_thing_that_comes_later_is_no_change_made_here(pair):  # noqa: F811
    """The node is pointed after the map was written: the next change there is taken, with no second copy kept."""
    a, b, pull, _ = pair
    make(b, "link", "decoy")
    board = a_map(a, "link", make(a, "link", "tickets").id)
    pull(b)
    a.session.add(WhiteboardObject(board_id=board.id, kind="rect", data="{}", updated_at=_at(9)))
    a.session.commit()
    pull(b)
    boards = b.session.scalars(select(Entry).where(Entry.is_board.is_(True))).all()
    assert len(boards) == 1 and len(b.session.scalars(select(WhiteboardObject)).all()) == 2


@pytest.mark.parametrize("kind", list(MODELS))
def test_a_private_map_too_with_the_other_computer_locked(keyed, kind):  # noqa: F811
    """A pass holds no key, so the map goes with its nodes sealed; the thing is one that came from the asker."""
    a, b, sync, keys = keyed
    keys.at(b)
    make(b, kind, "decoy"), make(b, kind, "tickets")
    keys.at(a)
    make(a, kind, "mine"), make(a, kind, "museum"), make(a, kind, "third")
    sync(a), sync(b)
    keys.at(a)
    model = MODELS[kind]
    for wanted in ("museum", "tickets"):
        row = next(r for r in a.session.scalars(select(model)) if named(r) == wanted)
        board = a_map(a, kind, row.id, 3)
        assert set_private(a.session, board, True)
        a.session.commit()
        for book in (b, a, b):
            assert sync(book)["error"] == ""
            assert stands_for(book) == wanted
        keys.at(a)
        for book in (a, b):
            for shape in book.session.scalars(select(WhiteboardObject)):
                book.session.delete(shape)
            for found in book.session.scalars(select(Entry).where(Entry.is_board.is_(True))):
                book.session.delete(found)
            book.session.commit()
