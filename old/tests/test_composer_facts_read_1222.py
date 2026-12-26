"""A run's time in hours and minutes, a plan that is no run, and a flight's number as airlines write it (audit 1222)."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

from tessellate.ai import composer_property, run_records

MADE = datetime(2026, 12, 1, 9, 0)


def _runs(content: str):
    return run_records.runs_of(SimpleNamespace(id=1, content=content, tags="[]", created_at=MADE))


@pytest.mark.parametrize(("line", "seconds"), [
    ("Ran 21 km in 2:04, legs heavy.", 2 * 3600 + 4 * 60),
    ("Ran 10 km in 1:02.", 3720),
    ("Parkrun 5 km in 22:41, a new best.", 22 * 60 + 41),
    ("Ran 42 km in 3:58:12.", 3 * 3600 + 58 * 60 + 12),
    ("Ran 1 km in 3:50 on the track.", 230),
])
def test_a_time_no_one_could_run_is_hours_and_minutes(line, seconds):
    runs = _runs(line)
    assert [r.seconds for r in runs] == [seconds]


@pytest.mark.parametrize("plan", [
    "# Running nutrition\n\nGel every 40 minutes, salt tab at 25 km.",
    "# Marathon running plan\n\nDrink at 10 km and 20 km, every 30 minutes after that.",
])
def test_a_plan_with_a_point_on_the_way_is_no_run(plan):
    assert _runs(plan) == []


@pytest.mark.parametrize("text", [
    "Lisbon flights booked: TAP TP1351 out on 14 October", "BA 245 leaves at 18:10", "Outbound is U2 8011", "Flight number: 88", "On flight LH441 to Boston",
])
def test_a_flight_number_is_seen_as_written(text):
    assert composer_property.held("flight", text)


@pytest.mark.parametrize("text", ["Budget: flights 312, apartment 940", "Flight on 14 October", "UK 2026 plans", "Q3 2026 targets", "The flight 2nd leg is long"])
def test_a_price_or_a_year_is_no_flight_number(text):
    assert not composer_property.held("flight", text)
