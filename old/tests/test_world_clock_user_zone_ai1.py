"""A world-clock answer reads the person's wall clock in the person's zone (audit 2026-12-21, AI-1).

`user_now()` is naive; `astimezone` read it in the server's zone, so every other city was out by the
difference between the two zones.
"""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from tessellate.ai import utilities
from tessellate.core import config


def test_london_is_utc_when_the_person_is_at_utc_plus_two(monkeypatch):
    plus_two = ZoneInfo("Europe/Athens")  # UTC+2 in winter
    instant = datetime(2026, 12, 21, 11, 36, tzinfo=timezone.utc)
    monkeypatch.setattr(config, "loaded_user_now", lambda: instant.astimezone(plus_two))
    naive_wall_clock = instant.astimezone(plus_two).replace(tzinfo=None)
    said = utilities.answer("what time is it in London", now=naive_wall_clock)
    assert said and "11:36" in said[0][1]
    tokyo = utilities.answer("what time is it in Tokyo", now=naive_wall_clock)
    assert "20:36" in tokyo[0][1]
