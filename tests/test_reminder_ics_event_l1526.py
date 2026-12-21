"""An event's end and place leave in the .ics file (L-timeline-1526).

A reminder is a point with a 15 minute stand-in end; an event (kind "event")
writes its own end_at as DTEND. A place, on either kind, is LOCATION, escaped
and folded like SUMMARY.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.api import routes_reminders

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(routes_reminders, "utcnow", lambda: NOW)


def _lines(client, reminder_id: int) -> list[str]:
    body = client.get(f"/reminders/{reminder_id}/export.ics").text
    return body.replace("\r\n ", "").split("\r\n")


def _make(client, **extra) -> int:
    body = {"text": "Lunch with Sam", "due_at": "2026-12-22T12:00:00Z", **extra}
    response = client.post("/reminders", json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_an_event_writes_its_own_end(client):
    lines = _lines(client, _make(client, kind="event", end_at="2026-12-22T13:30:00Z"))
    assert "DTSTART:20261222T120000Z" in lines
    assert "DTEND:20261222T133000Z" in lines


def test_a_reminder_without_an_end_keeps_its_present_shape(client):
    lines = _lines(client, _make(client))
    assert "DTEND:20261222T121500Z" in lines
    assert not any(line.startswith("LOCATION") for line in lines)


def test_an_event_without_an_end_keeps_the_stand_in(client):
    assert "DTEND:20261222T121500Z" in _lines(client, _make(client, kind="event"))


def test_a_place_is_escaped_and_folded(client):
    place = "Cafe, 5th; Main\nback room " + "x" * 90
    lines = _lines(client, _make(client, kind="event", end_at="2026-12-22T13:00:00Z", location=place))
    assert "LOCATION:Cafe\\, 5th\\; Main\\nback room " + "x" * 90 in lines


def test_a_reminder_with_a_place_writes_it(client):
    assert "LOCATION:Vet" in _lines(client, _make(client, location="Vet"))


def test_a_long_place_folds_at_75_octets(client):
    made = _make(client, location="y" * 120)
    body = client.get(f"/reminders/{made}/export.ics").text
    assert all(len(line.encode()) <= 75 for line in body.split("\r\n"))
