"""A count of time is said in the unit it was asked in, and money said in words is money (real-model run, 2026-12-26)."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer, composer_digest, recognise, utilities
from tessellate.ai.recognise_questions import gap_words, unit_asked
from tessellate.ai.recognise_units import worded_money

TODAY = date(2026, 12, 26)
NOTES = [
    {"id": 1, "content": "# Plumber\n\nSam fixed the kitchen tap on 3 December and charged 85 pounds.", "created_at": "2026-12-03T10:00:00"},
    {"id": 2, "content": "# Boiler\n\nServiced on 2 November 2026 by Heatwise.", "created_at": "2026-11-02T10:00:00"},
    {"id": 3, "content": "# Wedding\n\nPriya and Tom, 12 June 2027 at the barn.", "created_at": "2026-12-01T10:00:00"},
]


def _said(question: str, *ids: int) -> str:
    notes = [n for n in NOTES if n["id"] in ids]
    return (composer_digest.answer(question, notes, today=TODAY) or composer.compose(question, notes, today=TODAY))["text"]


@pytest.mark.parametrize(("question", "ids", "gap"), [
    ("how many weeks since the boiler service", (2,), "7 weeks and 5 days (54 days)"),
    ("how many days since the boiler service", (2,), "54 days"),
    ("how many weeks until the wedding", (3,), "24 weeks (168 days)"),
    ("how many months until the wedding", (3,), "5 months and 17 days (168 days)"),
])
def test_a_notes_day_is_counted_in_the_unit_asked(question, ids, gap):
    assert gap in _said(question, *ids)


@pytest.mark.parametrize(("question", "gap"), [
    ("how many weeks until 12 June 2027", "24 weeks (168 days)"),
    ("how many months until 12 June 2027", "5 months and 17 days (168 days)"),
    ("how many days until 12 June 2027", "168 days"),
])
def test_a_calendar_day_is_counted_in_the_unit_asked(question, gap):
    assert gap in "".join(part[1] for part in utilities.answer(question, now=datetime(2026, 12, 26, 10, 0)))


@pytest.mark.parametrize(("question", "unit"), [
    ("how many weeks until the wedding", "weeks"), ("months till release", "months"), ("how long until the wedding", "days"),
    ("how many days until the 3 weeks off", "days"), ("", "days"),
])
def test_the_unit_is_read_before_the_event(question, unit):
    assert unit_asked(question) == unit


@pytest.mark.parametrize(("low", "high", "unit", "said"), [
    (TODAY, date(2026, 12, 27), "weeks", "1 day"),
    (TODAY, date(2027, 1, 2), "weeks", "1 week (7 days)"),
    (TODAY, date(2027, 1, 20), "months", "25 days (3 weeks and 4 days)"),
    (date(2027, 1, 31), date(2027, 2, 28), "months", "1 month (28 days)"),
])
def test_a_gap_shorter_than_the_unit_is_days(low, high, unit, said):
    assert gap_words(low, high, unit) == said


@pytest.mark.parametrize(("text", "sums"), [
    ("Sam charged 85 pounds", [("£", 85.0)]), ("20 euros for lunch", [("€", 20.0)]), ("Rent is 1,150 pounds a month", [("£", 1150.0)]),
    ("Bought 5 pounds of flour", []), ("Bench press 60 pounds, 3 sets", []), ("Lost 6 pounds since May", []), ("85 rand", []),
])
def test_money_said_in_words(text, sums):
    assert [(sign, value) for sign, value, *_ in worded_money(text)] == sums
    assert [(m[2], m[1]) for m in recognise.measures(text) if m[0] == "money"] == sums


@pytest.mark.parametrize("question", ["how much did I pay Sam", "how much did I pay the plumber", "how much have I spent"])
def test_what_was_charged_is_what_was_paid(question):
    said = _said(question, 1)
    assert "£85" in said and "for charged" not in said
