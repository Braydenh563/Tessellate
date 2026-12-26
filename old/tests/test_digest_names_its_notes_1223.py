"""L-general-3051, L-general-3181: the no-model digest names the note each clause came from."""

from __future__ import annotations

from tessellate.ai import composer_happened


def _note(made, content):
    return {"created_at": made, "content": content}


def test_each_clause_names_its_note_and_a_one_liner_is_its_own_name():
    notes = [
        _note("2026-12-08T10:00", "Standup notes\nRaj is blocked on the API keys."),
        _note("2026-12-10T10:00", "Rent goes up to $1,950 in January."),
    ]
    said = composer_happened.happened(notes, [], "this week")
    assert said == (
        "This week: rent goes up to $1,950 in January; Raj is blocked on the API keys (Standup notes)."
    ), said
