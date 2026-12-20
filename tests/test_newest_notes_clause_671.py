"""L-chat-671: "Summarise my newest notes" kept the writer's slip as a word past the clause
("because of how busy with assignments you have been relaxing")."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer

NOTES = [{
    "id": 1, "title": "", "created_at": "2026-12-12T10:00:00", "tags": ["fitness"], "category": "Fitness",
    "content": "I am relaxing and picking up gym again because of how busy with assignments I've been relaxing.",
}]


def test_the_newest_notes_line_keeps_the_how_clause_whole():
    said = composer.compose("Summarise my newest notes", NOTES, today=date(2026, 12, 13), recent=True)["text"]
    assert "assignments you have been relaxing" not in said, said
    assert "how busy you have been with assignments" in said, said
