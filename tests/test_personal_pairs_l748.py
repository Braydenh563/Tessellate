"""First-person facts the notes state plainly are found (L-chat-748, deep audit composer C-20). Fixed day."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import personal

TODAY = date(2026, 12, 20)
NOTES = [
    {"id": 1, "content": "# About me\n\nI am 21. Pay is 28 dollars an hour.", "created_at": "2026-10-21T10:00:00"},
    {"id": 2, "content": "# Golf\n\nI started playing golf in March. Spent 85 dollars on golf balls and a glove.", "created_at": "2026-10-20T10:00:00"},
    {"id": 3, "content": "# Essay\n\nI asked about an extension on the essay. She gave me three extra days.", "created_at": "2026-12-10T10:00:00"},
]


@pytest.mark.parametrize("question,said", [
    ("how old am I", "You are 21"),
    ("how much do I earn an hour?", "Pay is 28 dollars an hour"),
    ("how much have I spent on golf?", "Spent 85 dollars on golf balls"),
    ("when did I start golf", "You started playing golf in March"),
    ("did I get an extension?", "She gave you three extra days"),
])
def test_a_plain_statement_answers_the_question(question, said):
    out = personal.answer(question, NOTES, TODAY)
    assert out and said in out["text"], out
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
    assert out["grounding"] and "going by your [" in out["text"] and " note of " in out["text"]


def test_no_statement_is_no_answer():
    assert personal.answer("how much do I earn an hour?", [NOTES[1]], TODAY) is None
