"""Put a removed whiteboard item back with no model (L-chat-297).

`delete_board_item` logs the item it took off (`before`, the whole state), and `restore_board_item` writes such a
state back with a new id. This planner reads that log for "put the Launch shape back on the whiteboard", names
only items Chat itself removed, and refuses one whose words are already on the board. The connectors that went
with the item are not in the log, so they stay off; the card says so.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

_ENTITY = {"card": "whiteboard_node", "shape": "whiteboard_sketch", "text": "whiteboard_object", "frame": "whiteboard_object"}
_TOOL_KIND = {"card": "card", "shape": "shape", "text": "object", "frame": "object"}
__all__ = ["_TOOL_KIND"]  # read as `board_restore._TOOL_KIND` by board_acts
_SEEN = 60


def _words(kind: str, before: dict, session: Session, _first_line) -> str:
    """The words a removed item showed, as `board_acts._board_items` shows its live ones. `_first_line` is lent by
    board_acts (its caller), so this module imports nothing back from it (the lazy import cycle ratchet)."""
    from tessellate.core.database import Entry

    if kind == "card":
        entry = session.get(Entry, before.get("entry_id") or 0)
        return "" if entry is None or entry.is_private or entry.is_deleted else _first_line(entry.content)
    try:
        data = json.loads(before.get("data") or "{}")
    except (TypeError, ValueError):
        return ""
    if not isinstance(data, dict):
        return ""
    if kind == "shape":
        return "" if str(data.get("type", "")).startswith("link-") else str(data.get("label") or "")
    return _first_line(str(data.get("content") or "")) if (before.get("kind") == "frame") == (kind == "frame") else ""


def removed(session: Session, kind: str, first_line) -> list[tuple]:
    """(words, log row id, state) of what Chat took off the default whiteboard, newest first, one per words."""
    from tessellate.core.database_models_more import AuditLog

    rows = session.scalars(
        select(AuditLog).where(AuditLog.action == "deleted", AuditLog.entity_type == _ENTITY[kind], AuditLog.detail.like("% deleted by the assistant"))
        .order_by(AuditLog.id.desc()).limit(_SEEN)
    )
    out: dict[str, tuple] = {}
    for row in rows:
        before = (row.payload or {}).get("before") or {}
        words = _words(kind, before, session, first_line) if before.get("board_id") is None else ""
        if words:
            out.setdefault(words.casefold(), (words, row.entity_id, before))
    return list(out.values())
