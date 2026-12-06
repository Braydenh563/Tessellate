"""L-chat-330 and L-chat-331: a quoted span is the note's own words; a salutation,
a repeated stop and a stale "yesterday" never reach the answer."""

from __future__ import annotations

import datetime as dt

from tessellate.ai import composer

TODAY = dt.date(2026, 12, 6)


def _note(i: int, content: str, month: int, day: int) -> dict:
    at = dt.datetime(2026, month, day, 10)
    return {"id": i, "content": content, "created_at": at, "updated_at": at, "category": "Personal"}


def _quoted(question: str, notes: list[dict]) -> list[tuple]:
    result = composer.compose(question, notes, today=TODAY)
    return [p for p in result["parts"] if p[0] == "quote"], result


def test_l330_code_is_quoted_as_written_and_is_a_span_of_the_note():
    notes = [_note(1, "# budget.py\n\nrent = 280\nfood = 90\nprint(rent + food)", 11, 8)]
    quotes, result = _quoted("what is in budget.py", notes)
    assert quotes
    for part in quotes:
        assert part[1].rstrip(".") in notes[0]["content"], part
    assert "Print(" not in result["text"] and "Rent = 280" not in result["text"]


def test_l331_salutation_and_double_stops_are_dropped_and_what_is_left_is_a_span():
    notes = [_note(1, "# Diary\n\nDear diary, tom and I got the dungeon project to compile!! Ten to go.", 11, 22)]
    result = composer.compose("what did I write about the dungeon project", notes, today=TODAY)
    assert "Dear diary" not in result["text"] and "!!" not in result["text"]


def test_l331_a_stale_yesterday_becomes_the_day_it_meant():
    notes = [_note(1, "# Gym\n\nBenched 70 kg for 3 yesterday. Felt strong.", 11, 5)]
    result = composer.compose("what did I write about the gym", notes, today=TODAY)
    assert "yesterday" not in result["text"] and "4 November" in result["text"]
