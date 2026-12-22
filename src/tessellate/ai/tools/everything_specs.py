"""The registry rows for `list_everything`, `list_boards` and `object_history` (L-chat-381); the handlers are in `everything.py` and `history.py`."""

from __future__ import annotations

from tessellate.ai.tools._common import ToolSpec
from tessellate.ai.tools.everything import _list_boards, _list_everything
from tessellate.ai.tools.history import _object_history

_SINCE = {"type": "string", "description": "From, inclusive: 2026-11-03"}
_UNTIL = {"type": "string", "description": "To, inclusive: 2026-11-17"}
_BY = {"type": "string", "enum": ["made", "edited"]}

EVERYTHING_SPECS = (
    ToolSpec(
        "list_everything",
        "List things of any kind by the day made or edited. Kinds: note, board, map, diagram, document, code, file, image, "
        "audio, recording, meeting, reminder, deck, goal, bookmark, contact, graph_view.",
        {
            "type": "object",
            "properties": {
                "kind": {"type": "string"},
                "since": _SINCE,
                "until": _UNTIL,
                "by": _BY,
                "query": {"type": "string", "description": "Words in the title or text; a | b finds either"},
                "limit": {"type": "integer"},
                "offset": {"type": "integer"},
            },
        },
        _list_everything,
        skill_only=True,
    ),
    ToolSpec(
        "list_boards",
        "Boards and maps by type and the day made or changed.",
        {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["board", "map"]},
                "since": _SINCE,
                "until": _UNTIL,
                "by": _BY,
                "query": {"type": "string"},
                "limit": {"type": "integer"},
                "offset": {"type": "integer"},
            },
        },
        _list_boards,
        skill_only=True,
    ),
    ToolSpec(
        "object_history",
        "When a thing was made and edited. Each edit says what changed; by title or kind and id.",
        {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "kind": {"type": "string"},
                "id": {"type": "integer"},
                "since": {"type": "string"},
                "until": {"type": "string"},
            },
        },
        _object_history,
        skill_only=True,
    ),
)
