"""Whiteboard: the board list's thumbnail fingerprints, read in bulk, and the
board history's reads of its items and their event log.

The rules every repository keeps are in `repo/__init__.py`: the route owns
the transaction (the history restore adds and deletes rows, never commits).
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import (
    LIKE_ESCAPE,
    Entry,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
)
from tessellate.core.database_models_more import AuditLog


def preview_stamps(db: Session, entries: list) -> dict[int | None, list]:
    """`_preview_fingerprint`'s four (count, newest) pairs for a page of boards
    (`Entry` rows, `None` for the default board) at once: one grouped query per table instead of four per board (audit K36).
    A board with nothing on a table gets the same `(0, "None")` the
    per-board query would have returned, so both paths build equal keys."""
    wanted = {None if entry is None else entry.id for entry in entries}
    empty = (0, "None")
    out: dict[int | None, list] = {b: [empty, empty, empty, empty] for b in wanted}
    queries = [
        (i, select(model.board_id, func.count(), func.max(model.updated_at)).group_by(model.board_id))
        for i, model in enumerate((WhiteboardNode, WhiteboardSketch, WhiteboardObject))
    ]
    queries.append((3, (
        select(WhiteboardNode.board_id, func.count(), func.max(Entry.updated_at))
        .select_from(WhiteboardNode)
        .join(Entry, Entry.id == WhiteboardNode.entry_id)
        .group_by(WhiteboardNode.board_id)
    )))
    for slot, query in queries:
        for board, count, newest in db.execute(query).all():
            if board in wanted:
                out[board][slot] = (count, str(newest))
    return out


def board_objects(db: Session, board_id: int) -> list[WhiteboardObject]:
    """A board's objects (frames, text, stickies, shapes), in no set order."""
    return list(db.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == board_id)))


def board_cards(db: Session, board_id: int) -> list[tuple[WhiteboardNode, Entry | None]]:
    """A board's note cards with their notes (`None` for a note gone from the table)."""
    nodes = list(db.scalars(select(WhiteboardNode).where(WhiteboardNode.board_id == board_id)))
    return [(node, db.get(Entry, node.entry_id)) for node in nodes]


def text_objects(db: Session, board_id: int, ids: list[int]) -> list[WhiteboardObject]:
    """The text objects (stickies) among `ids` that sit on this board."""
    where = (WhiteboardObject.board_id == board_id, WhiteboardObject.id.in_(set(ids)), WhiteboardObject.kind == "text")
    return list(db.scalars(select(WhiteboardObject).where(*where)).all())


def busiest_board_id(db: Session) -> int | None:
    """The board with the most objects (the performance budget's heavy board)."""
    return db.execute(
        select(WhiteboardObject.board_id).where(WhiteboardObject.board_id.is_not(None))
        .group_by(WhiteboardObject.board_id).order_by(func.count().desc()).limit(1)
    ).scalar()


def rows_on(db: Session, model, board_id: int | None) -> list:  # noqa: ANN001
    """Every row of one board-item table (card, drawing or object) on this
    board, or on the default board when `board_id` is None."""
    where = model.board_id.is_(None) if board_id is None else model.board_id == board_id
    return list(db.scalars(select(model).where(where)))


def _names_board(column: str, board_id: int | None):  # noqa: ANN202
    """An event whose payload's `column` (after or before) names this board."""
    path = f"$.{column}.board_id"
    if board_id is None:
        return func.json_type(AuditLog.payload, path) == "null"
    return func.json_extract(AuditLog.payload, path) == board_id


def items_logged_on(db: Session, entity_types: list[str], board_id: int | None) -> list[tuple[str, int | None]]:
    """(entity type, id) of every event whose before or after names this board."""
    return list(
        db.execute(
            select(AuditLog.entity_type, AuditLog.entity_id).where(
                AuditLog.entity_type.in_(entity_types),
                or_(_names_board("after", board_id), _names_board("before", board_id)),
            )
        )
    )


def logged_rows_on(db: Session, entity_types: list[str], board_id: int | None) -> list[AuditLog]:
    """Every event row whose before or after names this board, filtered in SQL."""
    return list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.entity_type.in_(entity_types),
                or_(_names_board("after", board_id), _names_board("before", board_id)),
            )
        )
    )


#: What the log calls each kind of thing on a board, and its table.
ITEMS = {"whiteboard_node": WhiteboardNode, "whiteboard_sketch": WhiteboardSketch, "whiteboard_object": WhiteboardObject}
#: The board a line about one names in words, which outlive its payload (`events.compact`): the last, a title may hold one.
_ON_BOARD = re.compile(r".*\b(?:on|off) board (\d+)\b", re.DOTALL)


def item_events(db: Session, board_id: int) -> list[AuditLog]:
    """Every line about a card, drawing or object that names this board, in its payload or its words."""
    worded = db.scalars(select(AuditLog).where(
        AuditLog.entity_type.in_(ITEMS), AuditLog.detail.contains(f" board {int(board_id)}", autoescape=True)))
    named = [row for row in worded if (found := _ON_BOARD.match(row.detail or "")) and int(found[1]) == board_id]
    return list({row.id: row for row in (*logged_rows_on(db, list(ITEMS), board_id), *named)}.values())


def events_of(db: Session, entity_type: str, ids: list[int]) -> list[AuditLog]:
    """The named items' events, oldest first."""
    return list(
        db.scalars(
            select(AuditLog).where(AuditLog.entity_type == entity_type, AuditLog.entity_id.in_(ids)).order_by(AuditLog.id.asc())
        )
    )


def children_of(db: Session, parent_id: int) -> list[WhiteboardObject]:
    """The objects directly under a topic, in no set order."""
    return list(db.scalars(select(WhiteboardObject).where(WhiteboardObject.parent_id == parent_id)).all())


def objects_of_kinds(db: Session, board_id: int | None, kinds: tuple[str, ...]) -> list[WhiteboardObject]:
    """The board's objects of these kinds (frames for bindings, words for a name)."""
    where = (WhiteboardObject.board_id == board_id, WhiteboardObject.kind.in_(kinds))
    return list(db.scalars(select(WhiteboardObject).where(*where)).all())


def board_nodes(db: Session, board_id: int) -> list[WhiteboardNode]:
    """The board's note cards, oldest first."""
    return list(db.scalars(select(WhiteboardNode).where(WhiteboardNode.board_id == board_id).order_by(WhiteboardNode.id)).all())


def entry(db: Session, entry_id: int) -> Entry | None:
    """The note behind a card."""
    return db.get(Entry, entry_id)


def entries(db: Session, ids: list[int]) -> list[Entry]:
    """The notes behind these cards."""
    return list(db.scalars(select(Entry).where(Entry.id.in_(ids))).all()) if ids else []


def made_by_key(db: Session, model: type, key: str):
    """The row of `model` a board outbox resend already made under `client_key`, or None."""
    return db.scalars(select(model).where(model.client_key == key)).first()


def object_by_id(db: Session, object_id: int) -> WhiteboardObject | None:
    """One board object (a map topic, a card) by id, or None."""
    return db.get(WhiteboardObject, object_id)


def audit_event(db: Session, event_id: int):
    """One audit-log row by id, or None (the board history's narrate route)."""
    from tessellate.core.database_models_more import AuditLog

    return db.get(AuditLog, event_id)


def add_row(db: Session, row: Any) -> Any:
    """Add a board item the restore just built and flush for its id."""
    db.add(row)
    db.flush()
    return row


def delete_row(db: Session, row: Any) -> None:
    """Delete a board item (the caller records the event and commits)."""
    db.delete(row)


def is_link_sketch():  # noqa: ANN202
    """A connector, read off the sketch's stored JSON without parsing it: the
    client writes `{"type":"link-…"}` (`JSON.stringify`, no space) and the AI
    tools `json.dumps` (a space), so both spellings are matched."""
    return or_(
        WhiteboardSketch.data.like('%"type":"link-%', escape=LIKE_ESCAPE),
        WhiteboardSketch.data.like('%"type": "link-%', escape=LIKE_ESCAPE),
    )


def add_rows(db: Session, rows: list) -> None:
    """Add several board items without a flush (the caller flushes when it needs ids)."""
    db.add_all(rows)


def flush(db: Session) -> None:
    """Flush pending board rows so they have ids."""
    db.flush()


def _grouped(db: Session, model, *where) -> dict:  # noqa: ANN001
    return dict(
        db.execute(
            select(model.board_id, func.count()).where(model.board_id.is_not(None), *where).group_by(model.board_id)
        ).all()
    )


def board_stats(db: Session) -> tuple[dict, dict, dict, dict, dict]:
    """Per-board counts of cards, sketches, objects and link sketches, and each board's last write."""
    node_counts = _grouped(db, WhiteboardNode)
    sketch_counts = _grouped(db, WhiteboardSketch)
    object_counts = _grouped(db, WhiteboardObject)
    link_counts = _grouped(db, WhiteboardSketch, is_link_sketch())
    touched: dict = {}
    for table in (WhiteboardNode, WhiteboardSketch, WhiteboardObject):
        for board_id, last in db.execute(select(table.board_id, func.max(table.updated_at)).group_by(table.board_id)).all():
            if last is not None and (board_id not in touched or last > touched[board_id]):
                touched[board_id] = last
    return node_counts, sketch_counts, object_counts, link_counts, touched


def counts_on(db: Session, board_id: int | None) -> tuple[int, int, int, int]:
    """(cards, sketches, objects, link sketches) on one board, or on the default board for None."""

    def where(model):  # noqa: ANN001, ANN202
        return model.board_id.is_(None) if board_id is None else model.board_id == board_id

    def count(model, *extra) -> int:  # noqa: ANN001
        return db.scalar(select(func.count()).select_from(model).where(where(model), *extra)) or 0

    return (
        count(WhiteboardNode),
        count(WhiteboardSketch),
        count(WhiteboardObject),
        count(WhiteboardSketch, is_link_sketch()),
    )


def board_note_ids(db: Session) -> list[int]:
    """Ids of every live note marked as a board (empty boards included)."""
    return list(db.scalars(select(Entry.id).where(Entry.is_board.is_(True), Entry.is_deleted.is_(False))).all())


def live_entries(db: Session, ids) -> list[Entry]:  # noqa: ANN001
    """The live notes with these ids, by id."""
    return list(db.scalars(select(Entry).where(Entry.id.in_(ids), Entry.is_deleted.is_(False)).order_by(Entry.id)).all())


def image_rows(db: Session) -> list[tuple[int, int | None, str]]:
    """(id, board id, JSON data) of every image object, by id."""
    return list(
        db.execute(
            select(WhiteboardObject.id, WhiteboardObject.board_id, WhiteboardObject.data)
            .where(WhiteboardObject.kind == "image")
            .order_by(WhiteboardObject.id)
        ).all()
    )


def objects_by_id(db: Session, board_id: int | None) -> list[WhiteboardObject]:
    """Every object on the board, by id (the order the canvas walks them in)."""
    where = WhiteboardObject.board_id.is_(None) if board_id is None else WhiteboardObject.board_id == board_id
    return list(db.scalars(select(WhiteboardObject).where(where).order_by(WhiteboardObject.id)))


def board_stamps(db: Session, board_id: int | None) -> list[tuple[int, str]]:
    """(count, latest update) of the cards, sketches and objects, then of the cards' notes, on one board."""

    def on(model):  # noqa: ANN001, ANN202
        return model.board_id.is_(None) if board_id is None else model.board_id == board_id

    stamps = []
    for model in (WhiteboardNode, WhiteboardSketch, WhiteboardObject):
        row = db.execute(select(func.count(), func.max(model.updated_at)).where(on(model))).one()
        stamps.append((row[0], str(row[1])))
    cards = db.execute(
        select(func.count(), func.max(Entry.updated_at))
        .select_from(WhiteboardNode)
        .join(Entry, Entry.id == WhiteboardNode.entry_id)
        .where(on(WhiteboardNode))
    ).one()
    stamps.append((cards[0], str(cards[1])))
    return stamps


def card_notes(db: Session, board_id: int | None) -> list[Entry]:
    """The notes behind a board's cards, in card order."""
    where = WhiteboardNode.board_id.is_(None) if board_id is None else WhiteboardNode.board_id == board_id
    return list(
        db.scalars(
            select(Entry).join(WhiteboardNode, WhiteboardNode.entry_id == Entry.id).where(where).order_by(WhiteboardNode.id)
        )
    )


def binned_entry_ids(db: Session, ids: list[int]) -> set[int]:
    """Of these note ids, the ones in the bin."""
    if not ids:
        return set()
    return set(db.scalars(select(Entry.id).where(Entry.id.in_(ids), Entry.is_deleted.is_(True))))


def _on(model, board_id: int | None):  # noqa: ANN001, ANN202
    return model.board_id.is_(None) if board_id is None else model.board_id == board_id


def sibling_count(db: Session, board_id: int | None, parent_id: int | None) -> int:
    """How many objects share this parent (None counts the roots) on the board."""
    parent = WhiteboardObject.parent_id == parent_id if parent_id is not None else WhiteboardObject.parent_id.is_(None)
    return db.scalars(
        select(func.count()).select_from(WhiteboardObject).where(_on(WhiteboardObject, board_id), parent)
    ).one()


def child_ids(db: Session, board_id: int | None, parent_ids: list[int]) -> list[int]:
    """Ids of the board's objects whose parent is one of these."""
    return list(
        db.scalars(
            select(WhiteboardObject.id).where(
                WhiteboardObject.parent_id.in_(parent_ids), _on(WhiteboardObject, board_id)
            )
        )
    )


def parent_map(db: Session, board_id: int | None) -> dict[int, int | None]:
    """Every object on the board as `id -> parent_id`, in one query."""
    rows = db.execute(
        select(WhiteboardObject.id, WhiteboardObject.parent_id).where(_on(WhiteboardObject, board_id))
    ).all()
    return {row[0]: row[1] for row in rows}


def objects_among(db: Session, board_id: int | None, ids) -> list[WhiteboardObject]:  # noqa: ANN001
    """The board's objects with these ids."""
    return list(db.scalars(select(WhiteboardObject).where(WhiteboardObject.id.in_(ids), _on(WhiteboardObject, board_id))))


def card_for_note(db: Session, entry_id: int, board_id: int | None) -> WhiteboardNode | None:
    """The one card a note has on this board, or None."""
    return db.scalar(select(WhiteboardNode).where(WhiteboardNode.entry_id == entry_id, _on(WhiteboardNode, board_id)))


def rows_by_ids(db: Session, model, ids: list[int]) -> list:  # noqa: ANN001
    """The rows of one board-item table with these ids."""
    return list(db.scalars(select(model).where(model.id.in_(ids))))


def children_among(db: Session, board_id: int | None, parent_ids: list[int]) -> list[WhiteboardObject]:
    """The board's objects whose parent is one of these."""
    return list(
        db.scalars(
            select(WhiteboardObject).where(WhiteboardObject.parent_id.in_(parent_ids), _on(WhiteboardObject, board_id))
        )
    )


def attachment(db: Session, attachment_id: int):  # noqa: ANN201
    """The file a map reference node points at, or None."""
    from tessellate.core.database import Attachment

    return db.get(Attachment, attachment_id)


def sketches_by_id(db: Session, board_id: int | None) -> list[WhiteboardSketch]:
    """Every drawing on the board, by id."""
    return list(db.scalars(select(WhiteboardSketch).where(_on(WhiteboardSketch, board_id)).order_by(WhiteboardSketch.id)))
