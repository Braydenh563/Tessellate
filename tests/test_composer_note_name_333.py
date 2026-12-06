"""L-chat-333: a title-less note is named by its first words in a summary line, and the line shows the rest. Fixed clock."""

from __future__ import annotations

from tessellate.ai import composer_study


def _line(content: str) -> str:
    return composer_study._summary_line({"id": 1, "content": content, "created_at": "2026-11-03T10:00:00Z", "tags": []})  # noqa: SLF001


def test_a_title_less_note_is_not_named_by_its_whole_text():
    line = _line("gym today. bench 60 kg for 5 reps, overhead press 40 kg. Felt strong.")
    assert line.startswith("- [**“gym today”**]"), line
    assert "Only a title" not in line and "Bench 60 kg" in line, line


def test_a_long_first_clause_is_six_words_then_an_ellipsis():
    line = _line("Dentist said to floss more and use mouthwash every night before bed")
    assert "“Dentist said to floss more and…”" in line and line.endswith("Use mouthwash every night before bed."), line


def test_a_title_only_note_is_still_only_a_title():
    assert "Only a title" in _line("Moss monster names")
