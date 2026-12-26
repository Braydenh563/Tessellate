"""Reading a named note (L-chat-742, deep audit composer C-14): "what is the first line of X" quotes X's opening,
and "find the note where I mention X" is a search for X. Fixed day."""

from __future__ import annotations

from datetime import date

from tessellate.ai import commands_notes, composer_digest

TODAY = date(2026, 12, 20)


def _view(i: int, title: str, body: str) -> dict:
    stamp = f"2026-10-1{i}T09:00:00"
    return {"id": i, "source_id": i, "title": title, "content": f"# {title}\n\n{body}", "tags": [], "category": "Journal", "created_at": stamp, "updated_at": stamp}


NOTES = [_view(1, "Golf", "I started playing golf in March. Spent 85 dollars."), _view(2, "Karen", "Karen changed the roster. Your manager is Karen.")]


def test_the_first_line_of_a_named_note_is_that_notes_own():
    said = composer_digest.answer("what's the first line of Karen", NOTES, today=TODAY)["text"]
    assert "begins: Karen changed the roster." in said and "Golf" not in said, said


def test_how_does_a_note_begin_names_the_note():
    said = composer_digest.answer("how does Golf begin", NOTES, today=TODAY)["text"]
    assert "**Golf** begins: I started playing golf in March." in said, said


def test_find_the_note_where_i_mention_x_searches_x():
    found = commands_notes._word_notes("find the note where I mention ramen")
    assert found == {"intent": "find", "about": "ramen"}, found
