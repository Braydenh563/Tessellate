"""A time that names its own zone: a stamp is that moment on the person's clock, and "3pm EST" is asked about.

Found by sending odd input to every route (2026-12-23): "remind me at 2026-12-24T10:00:00Z to call Ana" crashed the chat,
and "3pm EST" was kept as three o'clock here with nothing said."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from tessellate.ai.recognise import recognise
from tessellate.ai.recognise_reminders import parse_reminder_text

SYDNEY = ZoneInfo("Australia/Sydney")
NOW = datetime(2026, 12, 23, 9, tzinfo=SYDNEY)


@pytest.mark.parametrize("said, hour, minute", [("2026-12-24T10:00:00Z", 21, 0), ("2026-12-24 10:00:00+05:30", 15, 30)])
def test_a_stamp_with_a_zone_is_the_same_moment_here(said, hour, minute):
    due = parse_reminder_text(f"remind me to call Ana at {said}", NOW)["due_at"]
    assert due == datetime(2026, 12, 24, hour, minute, tzinfo=SYDNEY)
    assert due.utcoffset() == NOW.utcoffset()


def test_a_clock_with_no_zone_gets_times_with_none():
    for span in recognise("from 2026-12-24T10:00:00Z", now=NOW.replace(tzinfo=None)):
        assert getattr(span.value, "tzinfo", None) is None


@pytest.mark.parametrize("path, body", [("/chat", "question"), ("/entries", "content")])
def test_no_route_falls_over_a_stamp_with_a_zone(client, path, body):
    for ask in ("remind me at {} to call Ana", "start the screensaver after {}", "what did I do before {}"):
        assert client.post(path, json={body: ask.format("2026-12-24T10:00:00Z")}).status_code < 300
        assert client.get("/read", params={"q": ask.format("2026-12-24T10:00:00Z")}).status_code == 200


@pytest.mark.parametrize("said", ["3pm EST on Friday", "tomorrow 10:00 UTC", "9 am (PST) tomorrow"])
def test_another_places_time_is_asked_about(said):
    assert "What time is that where you are?" in parse_reminder_text(f"remind me to call Ana at {said}", NOW)["ask"]


@pytest.mark.parametrize("said", ["3pm AEDT on Friday", "3pm on Friday", "3pm tomorrow at the EST building"])
def test_the_persons_own_time_is_not(said):
    assert not parse_reminder_text(f"remind me to call Ana at {said}", NOW).get("ask")
