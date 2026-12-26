"""A day of the month said late on that day (L-general-6558)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai.reminder_parser import read_by_rule


@pytest.mark.parametrize(
    "said, now, due",
    [
        ("pay rent on the 31st", "2026-12-31T23:30", "2027-01-31T09:00"),
        ("pay rent on the 31st", "2026-01-31T23:30", "2026-03-31T09:00"),
        ("pay rent on the 31st", "2026-12-31T08:00", "2026-12-31T09:00"),
        ("gym on the 31st at 6pm", "2026-12-31T23:30", "2027-01-31T18:00"),
        ("gym on the 31st at 11:45pm", "2026-12-31T23:30", "2026-12-31T23:45"),
        ("pay rent on the last day of the month", "2026-02-28T23:30", "2026-03-31T09:00"),
        ("rent on the first of the month", "2026-12-01T23:30", "2027-01-01T09:00"),
        ("call mum on the 26th", "2026-12-26T23:59", "2027-01-26T09:00"),
        ("pay rent on the 31st of march", "2026-12-26T10:00", "2027-03-31T09:00"),
    ],
)
def test_the_day_meant(said: str, now: str, due: str) -> None:
    got = read_by_rule(said, datetime.fromisoformat(now))
    assert got["due_at"] == datetime.fromisoformat(due), got


@pytest.mark.parametrize(
    "said, now, asks",
    [
        ("party new year's eve", "2026-12-31T23:30", "What time on Thursday 31 December"),
    ],
)
def test_what_is_still_asked(said: str, now: str, asks: str) -> None:
    got = read_by_rule(said, datetime.fromisoformat(now))
    assert got["due_at"] is None and got["ask"].startswith(asks), got
