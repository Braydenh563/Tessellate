"""L-general-3181: with no model, each line of what a week held names the note
it came from, as a link."""

from __future__ import annotations

from tessellate.ai import composer_happened


def test_each_clause_links_its_note():
    notes = [
        {"id": 4, "content": "Launch plan\nDana agreed to move the launch to 15 January.", "created_at": "2026-11-03"},
        {"id": 9, "content": "Trip\nFlights cost $900 return.", "created_at": "2026-11-02"},
    ]
    said = composer_happened.happened(notes, [], "in November")
    assert "15 January ([Launch plan](#/notes/4));" in said
    assert "return ([Trip](#/notes/9))." in said
