"""A map's note node saves the note's title (`data.content`): a private note's words kept
outside the note, where the vault never sealed them. They are taken out of every write, out
of the rows and log lines already holding them, and nothing needs them back, since a public
note's node is named from the note."""

from __future__ import annotations

import json

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.core.database_models_more import AuditLog, WhiteboardObject


def _ref(kind: str | None, data) -> tuple[int | None, dict]:  # noqa: ANN001
    """The note a node's `data` points at and the parsed data, or None for any other item."""
    if kind != "note" or not isinstance(data, str):
        return None, {}
    try:
        parsed = json.loads(data)
    except ValueError:  # sealed with its private board, or not JSON
        return None, {}
    if not isinstance(parsed, dict) or not parsed.get("content"):
        return None, {}
    return parsed.get("ref_id"), parsed


def _without_title(data: dict) -> str:
    return json.dumps({**data, "content": ""}, separators=(",", ":"))


def _private(session_or_connection, ref: int) -> bool:  # noqa: ANN001
    return bool(session_or_connection.execute(select(Entry.is_private).where(Entry.id == ref)).scalar())


@event.listens_for(WhiteboardObject, "before_insert")
@event.listens_for(WhiteboardObject, "before_update")
def _on_write(mapper, connection, obj) -> None:  # noqa: ANN001
    ref, data = _ref(obj.kind, obj.data)
    if ref is not None and _private(connection, ref):
        obj.data = _without_title(data)


def kept_payload(session: Session, entity_type: str, payload, private: set[int] | None = None):  # noqa: ANN001, ANN201
    """An object event's payload as the log may keep it (`private`: notes known to be sealing)."""
    if entity_type != "whiteboard_object" or not isinstance(payload, dict):
        return payload

    def kept(value):  # noqa: ANN001, ANN202  (any JSON: a branch's delete and a Tidy list their states)
        if isinstance(value, list):
            return [kept(one) for one in value]
        if not isinstance(value, dict):
            return value
        ref, data = _ref(value.get("kind"), value.get("data"))
        if ref is None:
            return {name: kept(one) for name, one in value.items()}
        if private is None:
            with session.no_autoflush:
                hidden = _private(session, ref)
        else:
            hidden = ref in private
        return {**value, "data": _without_title(data)} if hidden else value

    return kept(payload)


def scrub(session: Session, entry_id: int | None = None) -> int:
    """One note's saved titles at sealing, or every private note's (the unlock sweep, for
    rows an older version left). How many rows changed."""
    private = {entry_id} if entry_id is not None else set(session.scalars(select(Entry.id).where(Entry.is_private.is_(True))))
    if not private:
        return 0
    changed = 0
    for obj in session.scalars(select(WhiteboardObject).where(WhiteboardObject.kind == "note")):
        ref, data = _ref(obj.kind, obj.data)
        if ref in private:
            obj.data = _without_title(data)
            changed += 1
    for row in session.scalars(select(AuditLog).where(AuditLog.entity_type == "whiteboard_object")):
        kept = kept_payload(session, row.entity_type, row.payload, private)
        if kept != row.payload:
            row.payload = kept
            changed += 1
    return changed
