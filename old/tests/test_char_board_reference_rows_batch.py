"""Characterisation of routes_entries_refs._board_reference_rows_batch (complexity seed L-world-class-916):
which boards a note is on, once each, cards before map objects, with the row's label and kind."""

from __future__ import annotations

import json

from tessellate.api import routes_entries_refs as refs
from tessellate.core.database import Entry, WhiteboardNode, WhiteboardObject


def _entry(session, content="note", settings=None):
    row = Entry(content=content, is_board=settings is not None, board_settings=settings)
    session.add(row)
    session.commit()
    return row


def _batch(session, ids):
    return refs._board_reference_rows_batch(session, ids)


def test_no_ids_answer_empty(session):
    assert _batch(session, []) == {}


def test_a_note_on_nothing_has_an_empty_row_list(session):
    note = _entry(session)
    assert _batch(session, [note.id]) == {note.id: []}


def test_a_card_on_a_whiteboard_and_a_note_object_on_a_map_are_told_apart(session):
    note = _entry(session)
    board = _entry(session, "# Plan board", json.dumps({"type": "whiteboard"}))
    mind = _entry(session, "# Ideas", json.dumps({"type": "map"}))
    session.add_all([
        WhiteboardNode(board_id=board.id, entry_id=note.id),
        WhiteboardObject(board_id=mind.id, kind="note", data=json.dumps({"ref_id": note.id}), x=0, y=0, z=1),
    ])
    session.commit()
    rows = _batch(session, [note.id])[note.id]
    assert rows == [
        {"kind": "board", "id": board.id, "label": "Plan board", "how": "on it"},
        {"kind": "map", "id": mind.id, "label": "Ideas", "how": "on it"},
    ]


def test_a_board_holding_the_note_twice_is_listed_once(session):
    note = _entry(session)
    mind = _entry(session, "# Ideas", json.dumps({"type": "map"}))
    session.add_all([
        WhiteboardNode(board_id=mind.id, entry_id=note.id),
        WhiteboardNode(board_id=mind.id, entry_id=note.id),
        WhiteboardObject(board_id=mind.id, kind="note", data=json.dumps({"ref_id": note.id}), x=0, y=0, z=1),
    ])
    session.commit()
    assert [r["id"] for r in _batch(session, [note.id])[note.id]] == [mind.id]


def test_an_object_of_another_kind_with_the_same_id_is_not_a_reference(session):
    note = _entry(session)
    mind = _entry(session, "# Ideas", json.dumps({"type": "map"}))
    session.add(WhiteboardObject(board_id=mind.id, kind="document", data=json.dumps({"ref_id": note.id}), x=0, y=0, z=1))
    session.commit()
    assert _batch(session, [note.id]) == {note.id: []}


def test_a_binned_board_is_not_listed(session):
    note = _entry(session)
    board = _entry(session, "# Gone", json.dumps({"type": "whiteboard"}))
    board.is_deleted = True
    session.add(WhiteboardNode(board_id=board.id, entry_id=note.id))
    session.commit()
    assert _batch(session, [note.id]) == {note.id: []}


def test_an_empty_board_title_is_named_by_kind(session):
    note = _entry(session)
    board = _entry(session, "", json.dumps({"type": "whiteboard"}))
    mind = _entry(session, "", json.dumps({"type": "map"}))
    session.add_all([WhiteboardNode(board_id=board.id, entry_id=note.id), WhiteboardNode(board_id=mind.id, entry_id=note.id)])
    session.commit()
    assert [(r["kind"], r["label"]) for r in _batch(session, [note.id])[note.id]] == [
        ("board", "Untitled board"),
        ("map", "Untitled map"),
    ]


def test_each_note_of_the_page_gets_its_own_rows(session):
    one, two = _entry(session, "one"), _entry(session, "two")
    board = _entry(session, "# B", json.dumps({"type": "whiteboard"}))
    session.add(WhiteboardNode(board_id=board.id, entry_id=two.id))
    session.commit()
    got = _batch(session, [one.id, two.id])
    assert got[one.id] == [] and [r["id"] for r in got[two.id]] == [board.id]


def test_object_data_that_cannot_be_read_or_has_a_foreign_ref_is_skipped(session, monkeypatch):
    note = _entry(session)
    board = _entry(session, "# B", json.dumps({"type": "map"}))
    monkeypatch.setattr(refs.references_repo, "boards_holding_cards", lambda s, w: [])
    objects = [
        (board.id, board, "{not json"),
        (board.id, board, json.dumps(["a list"])),
        (board.id, board, json.dumps({"ref_id": "7"})),
        (board.id, board, json.dumps({"ref_id": note.id + 1000})),
        (None, board, json.dumps({"ref_id": note.id})),
        (board.id, board, None),
    ]
    monkeypatch.setattr(refs.references_repo, "boards_holding_note_objects", lambda s, w, like: objects)
    assert _batch(session, [note.id]) == {note.id: []}
    objects.append((board.id, board, json.dumps({"ref_id": note.id})))
    assert [r["id"] for r in _batch(session, [note.id])[note.id]] == [board.id]


def test_a_card_with_no_board_id_is_skipped(session, monkeypatch):
    note = _entry(session)
    board = _entry(session, "# B", json.dumps({"type": "whiteboard"}))
    monkeypatch.setattr(refs.references_repo, "boards_holding_cards", lambda s, w: [(note.id, None, board)])
    monkeypatch.setattr(refs.references_repo, "boards_holding_note_objects", lambda s, w, like: [])
    assert _batch(session, [note.id]) == {note.id: []}


def test_a_note_is_capped_at_the_row_limit(session, monkeypatch):
    note = _entry(session)
    boards = [_entry(session, f"# B{i}", json.dumps({"type": "whiteboard"})) for i in range(refs.REFERENCE_ROWS_MAX + 5)]
    monkeypatch.setattr(refs.references_repo, "boards_holding_cards", lambda s, w: [(note.id, b.id, b) for b in boards])
    monkeypatch.setattr(refs.references_repo, "boards_holding_note_objects", lambda s, w, like: [])
    rows = _batch(session, [note.id])[note.id]
    assert len(rows) == refs.REFERENCE_ROWS_MAX and rows[0]["id"] == boards[0].id
