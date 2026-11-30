"""Characterisation of board_edit._edit_board_item beyond test_ai_board_edit (complexity seed L-world-class-916)."""

from __future__ import annotations

import json

from tessellate.ai import tools
from tessellate.core.database import WhiteboardObject, WhiteboardSketch
from tessellate.core.database_models_more import AuditLog

RECT = "M 10 20 L 110 20 L 110 80 L 10 80 Z"


def _edit(session, **args):
    return tools.execute_tool(session, "edit_board_item", args)


def test_a_shape_takes_fill_under_its_own_key_and_undo_restores_each(session):
    shape = WhiteboardSketch(data=json.dumps({"d": RECT, "shape": "rect", "label": "L", "fill": "#111111", "color": "#222222"}))
    session.add(shape)
    session.commit()
    out = _edit(session, kind="shape", item_id=shape.id, fill="abc", color="#DDEEFF", text="x" * 2500)
    session.refresh(shape)
    data = json.loads(shape.data)
    assert data["fill"] == "#abc" and data["color"] == "#ddeeff" and data["label"] == "x" * 2000
    assert out["changed"] == ["words", "colour", "fill"]
    assert out["label"] == "ph:pencil-simple Changed the shape's words and colour and fill"
    assert out["undo"] == {
        "tool": "edit_board_item",
        "arguments": {"kind": "shape", "item_id": shape.id, "text": "L", "color": "#222222", "fill": "#111111"},
    }
    assert session.query(AuditLog).filter(AuditLog.entity_type == "whiteboard_sketch").count() >= 1


def test_an_unset_old_value_is_left_out_of_the_undo(session):
    box = WhiteboardObject(kind="text", data=json.dumps({"content": "Hi"}), x=0, y=0, width=100, height=40)
    session.add(box)
    session.commit()
    out = _edit(session, kind="object", item_id=box.id, color="#112233", text="Yo")
    session.refresh(box)
    data = json.loads(box.data)
    assert data["content"] == "Yo" and data["color"] == "#112233"
    assert out["undo"]["arguments"] == {"kind": "object", "item_id": box.id, "text": "Hi"}


def test_nothing_to_change_is_refused(session):
    box = WhiteboardObject(kind="text", data=json.dumps({"content": "Hi"}), x=0, y=0, width=100, height=40)
    session.add(box)
    session.commit()
    assert _edit(session, kind="object", item_id=box.id)["error"] == "edit_board_item: " + "Nothing to change: give text, color, fill or fold."
    assert "colour" in _edit(session, kind="object", item_id=box.id, fill="zzz")["error"]


def test_fold_is_only_for_a_sticky_and_not_a_sticker_or_shape(session):
    sticker = WhiteboardObject(kind="text", data=json.dumps({"content": "S", "sticky": True, "sticker": True}), x=0, y=0, width=10, height=10)
    legacy = WhiteboardObject(
        kind="text", data=json.dumps({"content": "L", "border_color": "#e8d56a", "bg": "#fff3a0"}), x=0, y=0, width=10, height=10
    )
    shape = WhiteboardSketch(data=json.dumps({"d": RECT, "shape": "rect"}))
    session.add_all([sticker, legacy, shape])
    session.commit()
    for kind, row in (("object", sticker), ("shape", shape)):
        assert _edit(session, kind=kind, item_id=row.id, fold=True)["error"] == "edit_board_item: " + "Only a sticky note has a folded corner."
    out = _edit(session, kind="object", item_id=legacy.id, fold=True)
    session.refresh(legacy)
    assert json.loads(legacy.data)["fold"] is True and out["undo"]["arguments"]["fold"] is False


def test_an_invalid_object_change_is_refused_and_not_saved(session):
    box = WhiteboardObject(kind="text", data=json.dumps({"content": "Hi"}), x=0, y=0, width=100, height=40)
    session.add(box)
    session.commit()
    before = box.data
    from tessellate.api import routes_whiteboard

    original = routes_whiteboard.WhiteboardObjectData

    def boom(**_data):
        raise ValueError("bad")

    routes_whiteboard.WhiteboardObjectData = boom
    try:
        out = _edit(session, kind="object", item_id=box.id, text="x")
    finally:
        routes_whiteboard.WhiteboardObjectData = original
    assert out["error"] == "edit_board_item: " + "That change is not valid for this item: bad"
    session.rollback()
    session.refresh(box)
    assert box.data == before


def test_bad_kind_and_missing_item_are_refused(session):
    assert "kind must be one of" in _edit(session, kind="nope", item_id=1, text="x")["error"]
    assert "No object with id 999" in _edit(session, kind="object", item_id=999, text="x")["error"]
