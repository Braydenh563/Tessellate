"""The registry rows for `list_everything`, `list_boards` and `object_history` (L-chat-381); the handlers are in `everything.py` and `history.py`."""

from __future__ import annotations

from tessellate.ai.tools._common import ToolSpec
from tessellate.ai.tools.everything import _list_boards, _list_everything
from tessellate.ai.tools.history import _object_history

_SINCE = {"type": "string", "description": "From this date, inclusive: 2026-11-03, 'this month' or days back"}
_UNTIL = {"type": "string", "description": "To this date, inclusive: 2026-11-17"}
_BY = {"type": "string", "enum": ["made", "edited"], "description": "Only things made, or only edited, in the window; omit for either"}

EVERYTHING_SPECS = (
    ToolSpec(
        "list_everything",
        "Every kind (notes, boards, maps, diagrams, documents, code, files, images, audio, recordings, meetings, "
        "reminders, decks, goals, graph views) by the day made or edited: 'what did I make between 3 and 17 November'.",
        {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "One kind or a comma list; omit for all"},
                "since": _SINCE,
                "until": _UNTIL,
                "by": _BY,
                "query": {"type": "string", "description": "Words in the title"},
                "limit": {"type": "integer", "description": "Per page"},
                "offset": {"type": "integer", "description": "next_offset from the last call"},
            },
        },
        _list_everything,
    ),
    ToolSpec(
        "list_boards",
        "Boards and maps with the day each was made and last changed, and counts by type: 'what maps did I make this month'.",
        {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["board", "map"], "description": "Only boards or only maps"},
                "since": _SINCE,
                "until": _UNTIL,
                "by": _BY,
                "query": {"type": "string", "description": "Words in the name"},
                "limit": {"type": "integer", "description": "Per page"},
            },
        },
        _list_boards,
    ),
    ToolSpec(
        "object_history",
        "When a thing was made, how many times it was edited and when, with what changed: any kind, by title or by kind and id.",
        {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Its name or words in it"},
                "kind": {"type": "string", "description": "note, board, map, document, diagram, file, image, recording..."},
                "id": {"type": "integer", "description": "With kind, from a list tool"},
                "since": _SINCE,
                "until": _UNTIL,
            },
        },
        _object_history,
    ),
)
