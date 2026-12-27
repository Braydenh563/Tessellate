"""A one-line note's answer says its sentence once: it is not also the note's name after it (L-chat-8507)."""

from __future__ import annotations

from tests.test_note_named_8504 import answer_text


def test_a_one_line_note_is_not_named_by_the_line_just_said(client):
    client.post("/entries", json={"content": "Sam likes oat milk coffee"})
    client.post("/entries", json={"content": "Priya prefers green tea"})
    said = answer_text(client.post("/chat/stream", json={"question": "What does Sam like?"}))
    assert said.count("oat milk coffee") == 1, said
    assert "(#/notes/" in said, said
