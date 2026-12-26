"""L-chat-654: "summarise my fitness notes" over one Fitness and one Courses & Study note named the tied
category the counter happened to list first ("You have two notes in Courses & Study")."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_digest

TODAY = date(2026, 10, 11)
#: The Courses & Study note is listed first, so a first-of-the-tie pick names it.
NOTES = [
    {"id": 2, "content": "Fitness unit: assignment two on fitness training plans is due Friday, worth 20 percent.",
     "created_at": "2026-10-06T10:00:00", "category": "Courses & Study", "tags": []},
    {"id": 1, "content": "Fitness log: squats at 80 kg and a 5 km run on Monday. Fitness goal is a 10 km run by March.",
     "created_at": "2026-10-05T10:00:00", "category": "Fitness", "tags": []},
]


def _text(question: str, notes=NOTES) -> str:
    result = composer_digest.answer(question, notes, today=TODAY)
    assert result, question
    return result["text"]


def test_the_category_the_question_names_is_the_one_said():
    text = _text("summarise my fitness notes")
    #: Only the Fitness note is in Fitness, so it is summed up as that one note, not counted with the course's.
    assert ", in Fitness, in two points:" in text.split("\n", 1)[0], text
    assert "Courses" not in text and "assignment" not in text


def test_tied_categories_with_none_named_name_neither():
    first = _text("summarise this").split("\n", 1)[0]
    assert first.startswith("You have two notes") and "Fitness" not in first and "Courses" not in first, first
    assert "these notes" not in first, first


def test_an_untied_category_with_none_named_is_still_said():
    notes = [*NOTES, {**NOTES[0], "id": 3, "created_at": "2026-10-07T10:00:00", "content": "Fitness unit: lecture notes on pacing."}]
    assert _text("summarise this", notes).startswith("You have three notes in Courses & Study")
