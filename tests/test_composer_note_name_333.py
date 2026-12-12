"""L-chat-333: a title-less note is named by its first words in a summary line, and the line shows the rest. Fixed clock."""

from __future__ import annotations

from tessellate.ai import composer_frame, composer_study


def _line(content: str) -> str:
    return composer_study._summary_line({"id": 1, "content": content, "created_at": "2026-11-03T10:00:00Z", "tags": []})  # noqa: SLF001


def test_a_title_less_note_is_not_named_by_its_whole_text():
    line = _line("gym today. bench 60 kg for 5 reps, overhead press 40 kg. Felt strong.")
    #: Six words, never the first sentence (owner decision on L-chat-333): the name carries on into the rest.
    assert line.startswith("- [**“gym today. bench 60 kg for…”**]"), line
    assert "Only a title" not in line and line.endswith(": …5 reps, overhead press 40 kg. Felt strong."), line


def test_a_long_first_clause_is_six_words_then_an_ellipsis():
    line = _line("Dentist said to floss more and use mouthwash every night before bed")
    assert "“Dentist said to floss more and…”" in line and line.endswith(": …use mouthwash every night before bed."), line


def test_a_title_only_note_is_still_only_a_title():
    #: L-chat-485 (audit 16): a summary line never says "Only a title"; a note that is all name is its link alone.
    assert _line("Moss monster names") == "- [**Moss monster names**](#/notes/1)"


def test_two_notes_that_start_alike_get_two_names():
    # Before: both were “gym today” (the first sentence).
    a = {"id": 1, "content": "gym today. bench 60 kg for 5 reps, overhead press 40 kg."}
    b = {"id": 2, "content": "gym today. squats 80 kg, legs sore."}
    assert composer_frame.name_of(a) == "“gym today. bench 60 kg for…”"
    assert composer_frame.name_of(b) == "“gym today. squats 80 kg, legs…”"


def test_a_recap_row_shows_the_rest_after_the_name():
    from datetime import date

    from tessellate.ai import composer

    notes = [{"id": 5, "content": "gym today. squats 80 kg, legs sore.", "category": "Health", "tags": [], "created_at": "2026-11-25T10:00:00Z"}]
    text = composer.compose("what did I do on 25 November", notes, today=date(2026, 12, 6))["text"]
    assert "“gym today. squats 80 kg, legs…”" in text and "Gym today. squats" not in text, text


def test_a_title_only_note_is_not_quoted_as_if_written():
    # Before: "tell me about moss monster" ended with the bare line "Moss monster names".
    from datetime import date

    from tessellate.ai import composer

    notes = [
        {"id": 1, "content": "Moss monster names", "category": "Games", "tags": [], "created_at": "2026-12-04T10:00:00Z"},
        {"id": 2, "content": "# Moss monster\n\nA dungeon boss made of moss. It regrows after every hit.", "category": "Games", "tags": [], "created_at": "2026-10-20T10:00:00Z"},
        {"id": 3, "content": "What if the dungeon had a moss monster that grows when you water it", "category": "Games", "tags": [], "created_at": "2026-11-29T10:00:00Z"},
    ]
    text = composer.compose("tell me about moss monster", notes, today=date(2026, 12, 6))["text"]
    assert "Moss monster names" not in text, text
