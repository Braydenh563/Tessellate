"""L-general-3271: "tonight at 1" is one in the morning to come, not 13:00 today."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.ai import recognise, reminder_parser

MORNING = datetime(2026, 12, 22, 10, 0)


@pytest.mark.parametrize(
    ("said", "now", "due"),
    [
        ("tonight at 1", MORNING, datetime(2026, 12, 23, 1, 0)),
        ("at 1 tonight", MORNING, datetime(2026, 12, 23, 1, 0)),
        ("at 1 at night", MORNING, datetime(2026, 12, 23, 1, 0)),
        ("tonight at 3am", MORNING, datetime(2026, 12, 23, 3, 0)),
        ("tonight at 12", MORNING, datetime(2026, 12, 23, 0, 0)),
        ("tonight at 1", datetime(2026, 12, 22, 0, 30), datetime(2026, 12, 22, 1, 0)),
        ("tomorrow night at 2", MORNING, datetime(2026, 12, 24, 2, 0)),
        ("tonight at 7", MORNING, datetime(2026, 12, 22, 19, 0)),
        ("tonight at 13:00", MORNING, datetime(2026, 12, 22, 13, 0)),
        ("tonight at 1pm", MORNING, datetime(2026, 12, 22, 13, 0)),
    ],
)
def test_a_small_hour_said_with_tonight_is_after_midnight(said, now, due):
    assert recognise.resolve(said, now) == due


@pytest.mark.parametrize("said", ["call Sam tonight at 1", "call Sam at 1 tonight", "call Sam at 1 at night"])
def test_the_reminder_box_reads_it_the_same(said):
    read = reminder_parser.read_by_rule(said, MORNING.replace(tzinfo=timezone.utc))
    assert read["due_at"] == datetime(2026, 12, 23, 1, 0, tzinfo=timezone.utc), read
