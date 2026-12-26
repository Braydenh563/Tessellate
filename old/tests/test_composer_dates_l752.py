"""A note's written day leads a sentence only when the sentence has no time of its own, a habit is answered by its time,
and a "this week" is the week the note was written (L-chat-752, deep audit composer C-24). Fixed day."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_digest

TODAY = date(2026, 12, 20)
NOTES = [
    {"id": 2, "content": "# Golf\n\nI started playing golf in March. Spent 85 dollars on golf balls and a glove. I play every Saturday at 9am with Sam.", "created_at": "2026-10-20T10:00:00", "written": "20 October 2026"},
    {"id": 4, "content": "# Gym\n\nSkipped the gym twice this week. Back on Monday.", "created_at": "2026-11-10T10:00:00", "written": "10 November 2026"},
]


def _said(question: str) -> str:
    out = composer_digest.answer(question, NOTES, today=TODAY)
    return str((out or {}).get("text") or "")


def test_a_sentence_with_its_own_month_is_not_put_on_the_day_the_note_was_written():
    said = _said("when do I play golf")
    assert "On 20 October, you started" not in said and not said.startswith("On 20 October"), said


def test_a_habit_is_answered_by_its_time():
    assert _said("when do I play golf").startswith("You play every Saturday at 9am"), _said("when do I play golf")


@pytest.mark.parametrize("question", ["how often did I skip the gym", "what did I write about the gym"])
def test_this_week_is_the_week_the_note_was_written(question):
    said = _said(question)
    assert said.startswith("You skipped the gym twice in the week of 10 November"), said
    assert "30 November" not in said
