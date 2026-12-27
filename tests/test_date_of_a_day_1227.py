"""Asked for the date of a named day, the app works it out and reads no note."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import utilities

NOW = datetime(2026, 12, 27, 9, 0)


@pytest.mark.parametrize(("question", "day"), [
    ("what's the date on Friday?", "1 January 2027 is a Friday"),
    ("what is the date next Tuesday", "Tuesday"),
    ("what date is Friday", "1 January 2027 is a Friday"),
    ("what was the date last Monday", "21 December 2026 was a Monday"),
    ("what day was 25 December", "25 December 2026 was a Friday"),
    ("what day is 3 March", "3 March 2027 is a Wednesday"),
])
def test_a_named_day_has_its_date(question, day, monkeypatch):
    monkeypatch.setattr(utilities, "now_day", NOW.date)
    assert utilities.kind_of(question) == "dates"
    assert day in "".join(str(part[1]) for part in utilities.answer(question, NOW))


@pytest.mark.parametrize("question", ["what's the date of the party", "what date is the dentist", "what was the date on the invoice"])
def test_the_date_of_a_thing_stays_with_the_notes(question):
    assert utilities.kind_of(question) != "dates"
