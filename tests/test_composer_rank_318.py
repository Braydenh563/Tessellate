"""L-chat-318: a title-only note never leads and is never "the latest"; the defining note leads. Fixed clock."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer

TODAY = date(2026, 12, 6)


def _note(i: int, content: str, day: str) -> dict:
    return {"id": i, "content": content, "category": "Work", "tags": [], "created_at": f"{day}T10:00:00Z"}


NOTES = [
    _note(1, "Moss monster names", "2026-12-04"),
    _note(2, "Moss monster\nA dungeon boss made of moss. It regrows after every hit.", "2026-11-20"),
]


def test_a_title_only_note_is_not_the_latest():
    text = composer.compose("what's the latest on moss monster", NOTES, today=TODAY)["text"]
    assert "only its title" not in text.split("\n", 1)[0], text
    assert "regrows" in text.split("\n", 1)[0], text
