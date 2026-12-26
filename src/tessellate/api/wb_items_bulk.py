"""A board's bulk delete and bulk restore: one request for a whole selection.

**Why this exists** (L-whiteboard-108: deleting 200 items sent 200 `DELETE`s in series, 61 s
to empty, and a Ctrl+Z pressed meanwhile undid an earlier edit). A delete of a selection, Clear
everything, and the Undo of a bulk add each went one request and one render per item. These two
routes sit beside `items/save-many` and take the same shape (`nodes`, `sketches`, `objects`),
all or nothing in one transaction and one event, every id checked to be on the named board
before anything is written.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api.wb_board import _require_board
from tessellate.api.wb_items import _add_node, _add_object, _add_sketch, _process_image, _subtree
from tessellate.api.wb_model import (
    WhiteboardNodeBase,
    WhiteboardNodeOut,
    WhiteboardObjectBase,
    WhiteboardSketchIn,
    WhiteboardSketchOut,
    _object_to_out,
)
from tessellate.core import events
from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.core.deps import get_session
from tessellate.core.events import DELETED as _DELETED
from tessellate.core.events import node_state as _node_state
from tessellate.core.events import object_state as _object_state
from tessellate.core.events import sketch_state as _sketch_state
from tessellate.repo import whiteboard as whiteboard_repo

router = APIRouter()

MAX_PER_KIND = 5000


class ItemsDeleteMany(BaseModel):
    """The ids to delete, and the board they are on (`null` is the default board)."""

    board_id: int | None = None
    nodes: list[int] = Field(default_factory=list, max_length=MAX_PER_KIND)
    sketches: list[int] = Field(default_factory=list, max_length=MAX_PER_KIND)
    objects: list[int] = Field(default_factory=list, max_length=MAX_PER_KIND)


class ItemsRestoreMany(BaseModel):
    """Items to make again, each as its own `POST` body; the answer keeps their order."""

    nodes: list[WhiteboardNodeBase] = Field(default_factory=list, max_length=MAX_PER_KIND)
    sketches: list[WhiteboardSketchIn] = Field(default_factory=list, max_length=MAX_PER_KIND)
    objects: list[WhiteboardObjectBase] = Field(default_factory=list, max_length=MAX_PER_KIND)


def _on_board(db: Session, model, ids: list[int], board_id: int | None, noun: str) -> list:
    """Every row asked for, or 404: an id that is missing or on another board is a stale client."""
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="Each item is deleted once per batch.")
    rows = whiteboard_repo.rows_by_ids(db, model, ids) if ids else []
    if len(rows) != len(ids) or any(row.board_id != board_id for row in rows):
        raise HTTPException(status_code=404, detail=f"That {noun} could not be found.")
    return rows


def _link_ends(row: WhiteboardSketch) -> set[tuple[str, int]]:
    """The two (kind, id) ends a link sketch names; empty for a drawing."""
    try:
        data = json.loads(row.data or "{}")
    except (TypeError, ValueError):
        return set()
    if not isinstance(data, dict) or not str(data.get("type", "")).startswith("link-"):
        return set()
    return {
        (data.get("sourceKind") or "node", data.get("sourceId")),
        (data.get("targetKind") or "node", data.get("targetId")),
    }


def _drop_links_to(db: Session, board_id: int | None, doomed: set[tuple[str, int]], skip: set[int]) -> list[dict]:
    """The board's links with an end in `doomed`, removed in one pass and handed back as rows."""
    links = []
    for row in whiteboard_repo.rows_on(db, WhiteboardSketch, board_id):
        if row.id in skip or not (_link_ends(row) & doomed):
            continue
        links.append(WhiteboardSketchOut.model_validate(row).model_dump())
        whiteboard_repo.delete_row(db, row)
    return links


@router.post("/items/delete-many")
def delete_items(body: ItemsDeleteMany, db: Session = Depends(get_session)) -> dict:
    """Delete a selection in one request and one transaction.

    A map topic takes its whole branch (the single route's rule, `_subtree`), and every link
    that ends on something deleted goes with it. The answer holds the rows that went, so one
    Undo can make them again: `deleted` (objects, branches included), `links` (the cross-links
    that went with them) and the ids of the cards and sketches.

    Not `events.writes`, nor is `restore-many`: the board's History replays one row per item, and
    folding a selection into one row kept all but the first of them in every later moment."""
    _require_board(db, body.board_id)
    nodes = _on_board(db, WhiteboardNode, body.nodes, body.board_id, "node")
    sketches = _on_board(db, WhiteboardSketch, body.sketches, body.board_id, "sketch")
    asked = _on_board(db, WhiteboardObject, body.objects, body.board_id, "item")
    objects: dict[int, WhiteboardObject] = {}
    for obj in asked:
        for row in _subtree(db, obj):
            objects.setdefault(row.id, row)
    deleted = [_object_to_out(row).model_dump() for row in objects.values()]
    for row in nodes:
        events.record(db, "deleted", "whiteboard_node", row.id, f"card off board {row.board_id}", payload={"before": _node_state(row), "after": dict(_DELETED)})
    for row in sketches:
        events.record(db, "deleted", "whiteboard_sketch", row.id, f"drawing off board {row.board_id}", payload={"before": _sketch_state(row), "after": dict(_DELETED)})
    for row in objects.values():
        events.record(db, "deleted", "whiteboard_object", row.id, f"{row.kind} on board {row.board_id}", payload={"before": _object_state(row), "after": dict(_DELETED)})
    doomed = {("node", r.id) for r in nodes} | {("sketch", r.id) for r in sketches} | {("object", i) for i in objects}
    links = _drop_links_to(db, body.board_id, doomed, {r.id for r in sketches})
    for row in (*nodes, *sketches, *objects.values()):
        whiteboard_repo.delete_row(db, row)
    db.commit()
    return {"status": "ok", "nodes": [r.id for r in nodes], "sketches": [r.id for r in sketches], "deleted": deleted, "links": links}


@router.post("/items/restore-many")
def restore_items(body: ItemsRestoreMany, db: Session = Depends(get_session)) -> dict:
    """Make a set of items again in one request (the Undo of a bulk delete, the Redo of a bulk add).

    Each body is checked as its own `POST` is (board, note, object data), then all are written in
    one transaction, so a refused one writes none. The answer lists the new rows in the order
    sent, because they get new ids and the history has to follow them."""
    nodes = [_add_node(db, item) for item in body.nodes]
    sketches = [_add_sketch(db, item) for item in body.sketches]
    objects = [_add_object(db, item) for item in body.objects]
    db.commit()
    for row in (*nodes, *sketches, *objects):
        db.refresh(row)
    for obj in objects:
        _process_image(db, obj)
    return {
        "nodes": [WhiteboardNodeOut.model_validate(r).model_dump() for r in nodes],
        "sketches": [WhiteboardSketchOut.model_validate(r).model_dump() for r in sketches],
        "objects": [_object_to_out(r).model_dump() for r in objects],
    }
