"""Chat says an event as an event, its end with it, and a repeat on the days it falls (L-general-4719, 4720)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_plan
from tessellate.ai.composer_study import Ctx

NOW = datetime(2026, 12, 22, 10, 0)  # a Tuesday


def _r(text, due, **over):
    return {"id": len(text), "text": text, "due_at": due, "done": False, "entry_id": None, "priority": "normal", "kind": "reminder",
            "end_at": None, "location": "", "recurring": "none", "repeat_day": None, **over}


CONF = _r("Conference", datetime(2026, 12, 29, 9), end_at=datetime(2026, 12, 29, 12), kind="event", location="Town hall")
TRIP = _r("Trip", datetime(2026, 12, 30), end_at=datetime(2027, 1, 2, 23, 59), kind="event")
PLANTS = _r("Water plants", datetime(2026, 12, 22, 18), recurring="daily")
BINS = _r("Bins out", datetime(2026, 12, 23, 19), recurring="weekly")


def _say(question: str, *rows, now=NOW) -> str:
    reply = composer_plan.answer(Ctx(question=question, notes=[], now=now, reminders=list(rows)))
    assert reply is not None, question
    return reply.text


@pytest.mark.parametrize(("row", "words"), [
    (CONF, "Conference is on Tuesday 29 December, 9am to 12pm, at Town hall."),
    (TRIP, "Trip is from Wednesday 30 December to Saturday 2 January 2027."),
])
def test_when_is_an_event(row, words):
    assert words in _say(f"when is the {row['text'].lower()}", row)


def test_a_reminder_is_still_told_as_one():
    said = _say("when is the dentist", _r("Dentist", datetime(2026, 12, 29, 9)))
    assert "remind" in said and "9am" in said


def test_next_week_says_the_event_its_end_and_every_repeat():
    said = _say("what is on my calendar next week?", CONF, TRIP, PLANTS, BINS)
    assert "Conference (event, 9am to 12pm, at Town hall)" in said
    assert "Trip (event, until Saturday 2 January 2027)" in said
    assert said.count("Water plants (reminder, 6pm, every day)") == 1
    assert said.count("Bins out (reminder, 7pm)") == 1


def test_tomorrow_has_the_daily_one():
    assert "Water plants (reminder, 6pm" in _say("what's on tomorrow?", PLANTS)


def test_an_event_still_on_is_not_overdue():
    said = _say("what's on today?", TRIP, now=datetime(2026, 12, 31, 10))
    assert "Trip" in said and "was" not in said.lower().split("trip")[1][:40]
