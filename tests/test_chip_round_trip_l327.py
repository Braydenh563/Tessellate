"""L-chat-327: a chip is offered only when sending its text returns what it promises; a reminder is never set in a past year.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import composer_chips, follow_dates

NOW = datetime(2026, 12, 6, 10, 0)


def _history(day: str, answer: str) -> list[dict]:
    return [{"question": "when is the dentist", "answer": answer, "frame": {"dates": [day]}}]


def test_the_day_before_a_coming_day_keeps_its_year():
    said, ask = follow_dates.read("remind me the day before", _history("2026-12-24", "The dentist is on 24 December."), NOW, None)
    assert said is None and "23 December" in (ask or "") and "2027" not in (ask or ""), (said, ask)


def test_the_day_before_a_past_day_is_not_a_reminder_in_a_later_year():
    said, ask = follow_dates.read("remind me the day before", _history("2026-11-24", "The dentist was on 24 November."), NOW, None)
    assert said is None and ask and "2027" not in ask and "already come" in ask, (said, ask)


def test_no_reminder_chip_for_a_past_day_or_today():
    for day in ("2026-11-24", "2026-12-06"):
        chips = composer_chips._day_chips({"dates": [day]}, "", "2026-12-06")  # noqa: SLF001
        assert chips == [], (day, chips)
