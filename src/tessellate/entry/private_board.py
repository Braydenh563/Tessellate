"""A board's own data sealed with it: its objects, sketches, their logged
states and its cached picture (L-whiteboard-163). Its own module so that
`manager_private` (every route that makes a board private) and
`private_space` (a board joining a private space) both reach it without
importing each other (`tests/test_import_module_cycles.py`)."""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, WhiteboardObject, WhiteboardSketch, seal_row, unseal_row
from tessellate.core.database_models_more import AuditLog


def _board_items(session: Session, board_id: int) -> list:
    rows: list = list(session.scalars(select(WhiteboardSketch).where(WhiteboardSketch.board_id == board_id)))
    rows += list(session.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == board_id)))
    return rows


def _forget_thumb(board_id: int) -> None:
    """A board's cached picture is the board in the clear."""
    from tessellate.core import board_thumbs

    board_thumbs.forget(board_thumbs.data_dir_source(), [board_id])


def seal_board_items(session: Session, entry: Entry, key: bytes, *, hide_log: bool = False) -> None:
    """A board or map turned private: its existing objects and sketches, their
    logged states and its cached picture. `manager_private.set_private` calls
    this for every route that makes a board private (L-whiteboard-163).
    `hide_log`: a private space also stops the board's own lines naming it."""
    session.flush()
    for item in _board_items(session, entry.id):
        seal_row(item, every_column=True)
    _item_log(session, entry.id, key, seal=True)
    if hide_log:
        session.execute(
            update(AuditLog)
            .where(AuditLog.entity_type == "board", AuditLog.entity_id == entry.id)
            .values(detail="a private board", payload=None)
        )
    _forget_thumb(entry.id)


def unseal_board_items(session: Session, entry: Entry, key: bytes) -> None:
    """The reverse: its objects, sketches and their logged states written back
    plain, so an undo or replay never writes a sealed value into an open board."""
    session.flush()
    for item in _board_items(session, entry.id):
        unseal_row(item)
    _item_log(session, entry.id, key, seal=False)


def _item_log(session: Session, board_id: int, key: bytes, *, seal: bool) -> None:
    """The board's items' logged states carry their text: sealed with it and
    opened with it. Only the rows naming this board are loaded (SQL filter)."""
    from tessellate.core import crypto
    from tessellate.repo import whiteboard as whiteboard_repo

    for row in whiteboard_repo.logged_rows_on(session, ["whiteboard_sketch", "whiteboard_object"], board_id):
        payload = row.payload if isinstance(row.payload, dict) else None
        if not payload:
            continue
        changed = {}
        for side in ("before", "after"):
            state = payload.get(side)
            if not (isinstance(state, dict) and state.get("board_id") == board_id and isinstance(state.get("data"), str)):
                continue
            data = state["data"]
            if seal and not crypto.is_encrypted(data):
                changed[side] = {**state, "data": crypto.encrypt(key, data)}
            elif not seal and crypto.is_encrypted(data):
                changed[side] = {**state, "data": crypto.decrypt(key, data)}
        if changed:
            row.payload = {**payload, **changed}
