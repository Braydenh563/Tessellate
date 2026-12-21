"""L-chat-755: "what did I write today?" counts the rows it lists. A board or a mind map known only by its
category (no `kind` on the row) was counted as a note and listed as one."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import composer

ISO = "2026-12-21T08:00:00"
NOTES = [
    {"id": 1, "content": "# test\n\nstuff", "created_at": ISO, "category": "Board"},
    {"id": 2, "content": "# Semester plan\n\nweeks", "created_at": ISO, "category": "Mind map"},
    {"id": 3, "content": "Bought milk and eggs today.", "created_at": ISO, "kind": "note"},
    {"id": 4, "content": "Went for a run.", "created_at": ISO, "kind": "note"},
    {"id": 5, "content": "Plan\n\nBody text of a document", "created_at": ISO, "kind": "document", "category": "Document"},
]


def test_a_board_known_by_its_category_is_not_counted_or_listed_as_a_note():
    text = composer.compose("what did I write today?", NOTES, now=datetime(2026, 12, 21, 9, 30))["text"]
    assert text.startswith("You wrote two notes and made one document today"), text
    assert text.count("\n- ") == 3 and "test" not in text and "Semester plan" not in text, text
