"""The morning briefing holds the day's meetings: each with its time, who is coming and what the last one left open."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import briefing
from tests._clock import pin_clock

NOW = datetime(2026, 12, 28, 8, 0)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _said(session) -> str:
    return briefing.compose(session, NOW, NOW - timedelta(days=1))[1]


def test_the_days_meetings_come_first_in_order(client, session):
    for title, when, who in (
        ("Harbour sync", "2026-12-21 14:00", ["Priya", "Tomas"]),
        ("Harbour sync", "2026-12-28 14:00", ["Priya", "Tomas"]),
        ("Budget", "2026-12-28 09:30", []),
        ("Boat plans", "2026-12-29 09:30", ["Lena"]),
    ):
        client.post("/meetings", json={"title": title, "when": when, "attendees": who})
    client.post("/entries/1/meeting/append", json={"section": "Action items", "lines": ["- [ ] Send the quote", "- [x] Book a room"]})
    client.post("/entries/2/meeting/remind-start")
    said = _said(session)
    assert (
        "**Meetings today**\n- [Budget](#/notes/3), 09:30\n"
        "- [Harbour sync](#/notes/2), 14:00, with Priya and Tomas. Still open from last time: Send the quote"
    ) in said
    assert "Boat plans](" not in said
    #: Its own reminder is that row, not a second one.
    assert "Due today" not in said


def test_a_day_with_none_has_no_such_part_and_a_private_one_is_never_named(client, session):
    from tessellate.core.database import Entry

    client.post("/meetings", json={"title": "Clinic", "when": "2026-12-28 11:00", "attendees": []})
    session.get(Entry, 1).is_private = True
    session.commit()
    said = _said(session)
    assert "Meetings today" not in said and "Clinic" not in said


def test_the_dashboards_day_opens_with_them(client, session):
    from datetime import timezone

    from tessellate.ai import day_digest

    for title, when in (("Budget", "09:30"), ("Harbour sync", "14:00"), ("Boat plans", "16:00")):
        client.post("/meetings", json={"title": title, "when": f"2026-12-28 {when}", "attendees": ["Priya"]})
    lines = day_digest.compose(session, NOW.replace(tzinfo=timezone.utc))["lines"]
    assert [(line["text"], line["links"], line["source"]) for line in lines if line["part"] == "meetings"] == [
        ("Budget at 09:30, with Priya.", ["Budget"], {"entry_id": 1}),
        ("Harbour sync at 14:00, with Priya, and one more meeting today.", ["Harbour sync"], {"entry_id": 2}),
    ]
