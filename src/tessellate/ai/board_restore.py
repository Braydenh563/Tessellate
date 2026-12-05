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
_SEEN = 60


def _words(kind: str, before: dict, session: Session) -> str:
    """The words a removed item showed, as `board_acts._board_items` shows its live ones."""
    from tessellate.ai.board_acts import _first_line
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


def _removed(session: Session, kind: str) -> list[tuple]:
    """(words, log row id, state) of what Chat took off the default whiteboard, newest first, one per words."""
    from tessellate.core.database_models_more import AuditLog

    rows = session.scalars(
        select(AuditLog).where(AuditLog.action == "deleted", AuditLog.entity_type == _ENTITY[kind], AuditLog.detail.like("% deleted by the assistant"))
        .order_by(AuditLog.id.desc()).limit(_SEEN)
    )
    out: dict[str, tuple] = {}
    for row in rows:
        before = (row.payload or {}).get("before") or {}
        words = _words(kind, before, session) if before.get("board_id") is None else ""
        if words:
            out.setdefault(words.casefold(), (words, row.entity_id, before))
    return list(out.values())


def plan(session: Session, parsed: dict, c: dict) -> dict:
    from tessellate.ai import board_acts

    kind, wanted = parsed["kind"], parsed["name"]
    pick, why = board_acts._pick(_removed(session, kind), wanted, f"removed {kind}")
    if pick is None:
        return {"line": why}
    here = {r[0].casefold() for r in board_acts._board_items(session, kind)}
    if pick[0].casefold() in here:
        return {"line": f"“{pick[0]}” is already on the whiteboard."}
    keep = {"kind": _TOOL_KIND[kind], "old_id": pick[1], "state": pick[2], "links": []}
    label = f"Put “{pick[0]}” back on the whiteboard (its connectors stay off)"
    return board_acts._say(c, label, board_acts._step("restore_board_item", item=json.dumps(keep)))
