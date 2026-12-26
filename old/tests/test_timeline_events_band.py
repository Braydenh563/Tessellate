"""Events on the timeline feed (L-timeline-22, L-timeline-23): a row carries its end, location and people."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.core import database
from tessellate.core.database import Entity
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _rows(client):
    return client.get("/timeline?scale=day").json()["rows"]


def _make(client, **over):
    start = database.utcnow() + timedelta(days=1)
    body = {"text": "Lunch with Sam", "due_at": start.isoformat(), "kind": "event",
            "end_at": (start + timedelta(hours=2)).isoformat(), "location": "Corner cafe", "people": ["Sam", "Nobody"], **over}
    made = client.post("/reminders", json=body)
    assert made.status_code == 201, made.text
    return start


def test_an_event_row_says_where_it_ends_and_who_was_there(client, session):
    session.add(Entity(name="Sam", kind="person"))
    session.commit()
    start = _make(client)
    row = next(r for r in _rows(client) if r["kind"] == "reminder")
    assert row["event"] is True
    assert row["end_at"][:16] == (start + timedelta(hours=2)).isoformat()[:16]
    assert row["location"] == "Corner cafe"
    names = {p["name"]: p["entity_id"] for p in row["people"]}
    assert names["Sam"] is not None and names["Nobody"] is None
    assert "until" not in row or row["until"] is None  # the same day: the hour span carries it


def test_an_event_that_runs_into_another_day_carries_that_day(client):
    start = database.utcnow() + timedelta(days=1)
    _make(client, text="Conference", due_at=start.isoformat(), end_at=(start + timedelta(days=2)).isoformat(), people=[])
    row = next(r for r in _rows(client) if r["kind"] == "reminder")
    assert row["until"] == (start + timedelta(days=2)).date().isoformat()


def test_a_plain_reminder_row_is_not_an_event(client):
    due = (database.utcnow() + timedelta(days=1)).isoformat()
    client.post("/reminders", json={"text": "call", "due_at": due})
    row = next(r for r in _rows(client) if r["kind"] == "reminder")
    assert row["event"] is False and row["people"] == [] and row["location"] is None
