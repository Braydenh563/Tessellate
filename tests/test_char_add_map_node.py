"""Characterisation of tools.whiteboard._add_map_node (complexity seed L-world-class-916):
each refusal with its message, the kinds of node and the row it writes."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import tools
from tessellate.ai.tools._common import ToolError
from tessellate.core.database import Entry, WhiteboardObject


def _note(session, content="a note body", private=False):
    entry = Entry(content=content, is_private=private)
    session.add(entry)
    session.commit()
    return entry


def _add(session, **args):
    return tools.TOOLS["add_map_node"].handler(session, args)


@pytest.fixture()
def board(session):
    made = tools.TOOLS["create_mindmap"].handler(session, {"title": "Map"})
    return made["board_id"], made["root_id"]


@pytest.mark.parametrize("missing", [None, ""])
def test_a_missing_board_id_is_refused(session, missing):
    with pytest.raises(ToolError, match="board_id is required: call create_mindmap or read_mindmap first."):
        _add(session, board_id=missing, text="x")


def test_an_unknown_or_binned_board_is_refused(session, board):
    with pytest.raises(ToolError, match="No board with id 99999"):
        _add(session, board_id=99999, text="x")
    session.get(Entry, board[0]).is_deleted = True
    session.commit()
    with pytest.raises(ToolError, match=f"No board with id {board[0]}"):
        _add(session, board_id=board[0], text="x")


def test_an_unknown_kind_is_refused(session, board):
    with pytest.raises(ToolError) as caught:
        _add(session, board_id=board[0], kind="blob", text="x")
    assert str(caught.value) == (
        "Unknown node kind 'blob', use 'topic' for text, or 'note' to put an existing note on the map."
    )


def test_a_topic_needs_text(session, board):
    with pytest.raises(ToolError, match="text is required for a topic node."):
        _add(session, board_id=board[0], text="   ")


def test_a_blank_kind_means_topic_and_the_text_is_stripped(session, board):
    got = _add(session, board_id=board[0], kind="  ", text="  Idea  ")
    row = session.get(WhiteboardObject, got["node_id"])
    assert (got["kind"], got["text"], got["parent_id"]) == ("topic", "Idea", None)
    assert row.kind == "topic" and json.loads(row.data) == {"content": "Idea"} and row.z == 1
    assert got["label"] == "ph:tree-structure Added “Idea” to the map"


def test_a_child_hangs_off_its_parent(session, board):
    got = _add(session, board_id=board[0], parent_id=board[1], text="Child")
    row = session.get(WhiteboardObject, got["node_id"])
    assert got["parent_id"] == board[1] == row.parent_id and got["board_id"] == board[0]


def test_a_parent_on_another_board_or_missing_is_refused(session, board):
    other = tools.TOOLS["create_mindmap"].handler(session, {"title": "Other"})
    for bad in (other["root_id"], 99999):
        with pytest.raises(ToolError) as caught:
            _add(session, board_id=board[0], parent_id=bad, text="x")
        assert str(caught.value) == f"No node with id {bad} on board {board[0]}: call read_mindmap for the ids."


def test_a_blank_parent_id_is_a_root_level_node(session, board):
    assert _add(session, board_id=board[0], parent_id="", text="x")["parent_id"] is None


def test_a_note_node_takes_its_text_from_the_note_and_keeps_the_reference(session, board):
    note = _note(session, "a note body")
    got = _add(session, board_id=board[0], kind="note", note_id=note.id)
    row = session.get(WhiteboardObject, got["node_id"])
    assert got["text"] == "a note body" and json.loads(row.data) == {"content": "a note body", "ref_id": note.id}


def test_a_note_node_keeps_given_text(session, board):
    note = _note(session)
    got = _add(session, board_id=board[0], kind="note", note_id=note.id, text="Mine")
    assert got["text"] == "Mine"


def test_a_private_or_missing_note_is_refused(session, board):
    private = _note(session, private=True)
    with pytest.raises(ToolError, match=f"Note #{private.id} is private, so it isn't available to the AI"):
        _add(session, board_id=board[0], kind="note", note_id=private.id)
    with pytest.raises(ToolError, match="No note with id 99999"):
        _add(session, board_id=board[0], kind="note", note_id=99999)


@pytest.mark.parametrize("kind", ["document", "file", "link"])
def test_other_reference_kinds_need_a_ref_id(session, board, kind):
    with pytest.raises(ToolError) as caught:
        _add(session, board_id=board[0], kind=kind, text="x")
    assert str(caught.value) == f"A '{kind}' node needs ref_id: the id of the {kind} it stands for."
    got = _add(session, board_id=board[0], kind=kind, ref_id="7", text="Doc")
    assert json.loads(session.get(WhiteboardObject, got["node_id"]).data) == {"content": "Doc", "ref_id": 7}


def test_a_reference_node_may_have_no_text(session, board):
    got = _add(session, board_id=board[0], kind="link", ref_id=3)
    assert got["text"] == "" and json.loads(session.get(WhiteboardObject, got["node_id"]).data) == {
        "content": "",
        "ref_id": 3,
    }
