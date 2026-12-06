"""L-chat-318: a title-only note never leads and is never "the latest"; the defining note leads. Fixed clock."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer, composer_rank

TODAY = date(2026, 12, 6)


def _note(i: int, content: str, day: str) -> dict:
    return {"id": i, "content": content, "category": "Work", "tags": [], "created_at": f"{day}T10:00:00Z"}


NOTES = [
    _note(1, "Moss monster names", "2026-12-04"),
    _note(2, "Moss monster\nA dungeon boss made of moss. It regrows after every hit.", "2026-11-20"),
]


def test_a_title_only_note_is_not_the_latest():
    text = composer.compose("what's the latest on moss monster", NOTES, today=TODAY)["text"]
    assert "only its title" not in text.split("\n", 1)[0], text
    assert "regrows" in text.split("\n", 1)[0], text


GYM = [
    _note(11, "# Gym routine\n\nMonday: squats and rows. Wednesday: bench and pull-ups. Friday: deadlifts.", "2026-09-10"),
    _note(12, "# Meal prep\n\nCook rice and chicken on Sunday before the gym. Four boxes for the week.", "2026-11-30"),
    _note(13, "# Banana oat pancakes\n\nTwo bananas, a cup of oats, two eggs. Good after the gym.", "2026-12-02"),
    _note(14, "gym today. bench 60 kg for 5 reps, overhead press 40 kg. Felt strong.", "2026-11-20"),
    _note(15, "gym today. squats 80 kg, legs sore.", "2026-11-25"),
    _note(16, "skipped the gym, too tired", "2026-12-01"),
    _note(17, "Gym playlist", "2026-12-04"),
]


@pytest.mark.parametrize("question", ["gym", "tell me about the gym", "what do I know about gym"])
def test_the_note_titled_for_the_subject_leads_every_overview(question):
    # Before: the newer title-less "gym today" notes led and Gym routine came last (3 of 3 questions).
    text = composer.compose(question, GYM, today=TODAY)["text"]
    first = text.split("\n\n", 1)[0]
    assert "squats and rows" in first, text


def test_one_order_title_then_tag_then_body_and_a_title_only_note_last():
    tagged = dict(_note(18, "Leg day went well.", "2026-12-05"), tags=["gym"])
    order = [n["id"] for n in composer_rank.ranked([GYM[6], GYM[3], tagged, GYM[1], GYM[0]], "gym")]
    assert order == [11, 18, 14, 12, 17], order
    assert composer_rank.tier(GYM[0], "gym routine") == 0


def test_a_title_only_note_is_not_told_in_the_latest_chronology():
    # Before: "Before that, on 4 December: Moss monster names" under a 29 November lead.
    notes = NOTES + [_note(3, "What if the dungeon had a moss monster that grows when you water it", "2026-11-29")]
    text = composer.compose("what's the latest on moss monster", notes, today=TODAY)["text"]
    assert "Moss monster names" not in text, text
