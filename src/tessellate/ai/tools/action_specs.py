"""Schemas for the six notebook actions (see `notebook_actions`)."""

from __future__ import annotations

from tessellate.ai.tools._common import ToolSpec
from tessellate.ai.tools.notebook_actions import (
    DEFAULT_CARDS,
    MAX_CARDS,
    SETTINGS,
    _duplicate_board,
    _export_note,
    _export_notes,
    _rename_board,
    _set_setting,
    _start_flashcards,
    _start_quiz,
)

_BOARD = {"board": {"type": "string", "description": "Its name"}, "board_id": {"type": "integer"}}
_STUDY = {
    "type": "object",
    "properties": {
        "note_id": {"type": "integer"},
        "title": {"type": "string", "description": "A note's title"},
        "tag": {"type": "string"},
        "category": {"type": "string"},
        "topic": {"type": "string", "description": "Words the notes hold"},
        "count": {"type": "integer", "description": f"Default {DEFAULT_CARDS}, most {MAX_CARDS}"},
    },
}

ACTION_SPECS = (
    ToolSpec(
        "rename_board",
        "Rename a board or map, by name or board_id.",
        {"type": "object", "properties": {**_BOARD, "title": {"type": "string", "description": "The new name"}}, "required": ["title"]},
        _rename_board,
        skill_only=True,
    ),
    ToolSpec(
        "duplicate_board",
        "Copy a board or map. Its cards become new notes.",
        {"type": "object", "properties": _BOARD},
        _duplicate_board,
        skill_only=True,
    ),
    ToolSpec(
        "export_note",
        "Save one note as a markdown file and download it.",
        {"type": "object", "properties": {"note_id": {"type": "integer"}, "title": {"type": "string"}}},
        _export_note,
        skill_only=True,
    ),
    ToolSpec(
        "export_notes",
        "Save notes as one markdown zip, by ids, tag, category or topic. Private notes are left out.",
        {
            "type": "object",
            "properties": {
                "note_ids": {"type": "array", "items": {"type": "integer"}},
                "tag": {"type": "string"},
                "category": {"type": "string"},
                "topic": {"type": "string", "description": "Words the notes hold"},
            },
        },
        _export_notes,
        skill_only=True,
    ),
    ToolSpec(
        "set_setting",
        "Change an app setting. One of: " + ", ".join(SETTINGS) + ". Value on, off or a persona name. Text size, zoom, theme and screensaver (start, on, off, clock, 10 minutes) change on the person's screen.",
        {"type": "object", "properties": {"setting": {"type": "string"}, "value": {"type": "string"}}, "required": ["setting", "value"]},
        _set_setting,
        skill_only=True,
    ),
    ToolSpec(
        "start_quiz",
        "Quiz the person on notes, by note, tag, category or topic. Ask one question at a time.",
        _STUDY,
        _start_quiz,
        skill_only=True,
    ),
    ToolSpec(
        "start_flashcards",
        "Flashcards from notes, by note, tag, category or topic.",
        _STUDY,
        _start_flashcards,
        skill_only=True,
    ),
)
