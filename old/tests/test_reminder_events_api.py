"""Calendar events (TIMELINE_PLAN 12 rows 7 and 8): a reminder with a kind and an end; the place and people are the reminder detail's `location` and `people`."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests._clock import pin_clock
from tessellate.core.database import Entity, Reminder

#: The module's one clock, fixed (the past-time rule and the done mark both read it).
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _event(client, **over):
    body = {"text": "Lunch with Sam", "due_at": "2026-12-22T12:00:00Z", "kind": "event", "end_at": "2026-12-22T13:30:00Z",
            "location": "The Corner Cafe", "people": ["Sam", "Priya"], **over}
    return client.post("/reminders", json=body)


def test_an_event_keeps_its_span_place_and_people(client):
    made = _event(client)
    assert made.status_code == 201, made.text
    out = made.json()
    assert (out["kind"], out["location"]) == ("event", "The Corner Cafe")
    assert out["end_at"].startswith("2026-12-22T13:30")
    assert out["people"] == ["Sam", "Priya"]
    again = client.get("/reminders").json()[0]
    assert again["kind"] == "event" and again["location"] == "The Corner Cafe"


def test_a_plain_reminder_has_no_span_place_or_people(client):
    out = client.post("/reminders", json={"text": "call", "due_at": "2026-12-22T12:00:00Z"}).json()
    assert (out["kind"], out["end_at"], out["location"], out["people"]) == ("reminder", None, "", [])


def test_an_end_before_the_start_is_refused(client):
    refused = _event(client, end_at="2026-12-22T11:00:00Z")
    assert refused.status_code == 422
    assert "end" in refused.json()["detail"].lower()


def test_an_end_on_a_reminder_is_refused(client):
    refused = client.post("/reminders", json={"text": "call", "due_at": "2026-12-22T12:00:00Z", "end_at": "2026-12-22T13:00:00Z"})
    assert refused.status_code == 422
    kept = client.post("/reminders", json={"text": "call", "due_at": "2026-12-22T12:00:00Z", "location": "home"})
    assert kept.status_code == 201 and kept.json()["location"] == "home"


def test_an_event_made_a_reminder_again_loses_its_end_and_keeps_its_place(client):
    made = _event(client).json()
    out = client.put(f"/reminders/{made['id']}", json={"kind": "reminder"}).json()
    assert (out["kind"], out["end_at"], out["location"], out["people"]) == ("reminder", None, "The Corner Cafe", ["Sam", "Priya"])


def test_a_place_and_people_on_a_plain_reminder_are_kept(client):
    out = client.post("/reminders", json={"text": "call", "due_at": "2026-12-22T12:00:00Z", "location": "home", "people": ["Sam"]}).json()
    assert (out["kind"], out["location"], out["people"]) == ("reminder", "home", ["Sam"])


def test_a_past_event_can_be_logged_and_is_stored_done(client):
    out = _event(client, due_at="2026-12-19T10:00:00Z", end_at="2026-12-19T11:00:00Z").json()
    assert out["done"] is True
    still = _event(client, due_at="2026-12-20T11:00:00Z", end_at="2026-12-20T13:00:00Z").json()
    assert still["done"] is False  # running now: it has not ended


def test_a_past_reminder_is_still_refused(client):
    refused = client.post("/reminders", json={"text": "call", "due_at": "2026-12-19T10:00:00Z"})
    assert refused.status_code == 422


def test_people_link_to_the_entity_page_where_one_exists(client, session):
    entity = Entity(name="Sam")
    session.add(entity)
    session.commit()
    from tessellate.repo import reminders as reminder_repo

    names = _event(client).json()["people"]
    assert names == ["Sam", "Priya"]
    assert reminder_repo.people_links(session, names) == [{"name": "Sam", "entity_id": entity.id}, {"name": "Priya", "entity_id": None}]


def test_people_are_tidied_and_never_create_entities(client, session):
    out = _event(client, people=[" Sam ", "sam", "", "Priya"]).json()
    assert out["people"] == ["Sam", "Priya"]
    assert session.query(Entity).count() == 0


def test_an_event_edits_its_end_place_and_people(client):
    made = _event(client).json()
    out = client.put(f"/reminders/{made['id']}", json={"location": "Home", "people": ["Ana"], "end_at": "2026-12-22T14:00:00Z"}).json()
    assert out["location"] == "Home" and out["people"] == ["Ana"]
    assert out["end_at"].startswith("2026-12-22T14:00")
    cleared = client.put(f"/reminders/{made['id']}", json={"location": "", "people": []}).json()
    assert cleared["location"] == "" and cleared["people"] == []


def test_a_start_past_an_end_sent_with_it_is_refused_on_edit(client):
    """The start alone takes the end with it since L-general-4723 (`test_event_moves_1222`); two times that disagree are still refused."""
    made = _event(client).json()
    refused = client.put(f"/reminders/{made['id']}", json={"due_at": "2026-12-23T12:00:00Z", "end_at": made["end_at"]})
    assert refused.status_code == 422


def test_a_binned_event_keeps_its_fields_on_restore(client, session):
    made = _event(client).json()
    deleted = client.delete(f"/reminders/{made['id']}")
    restored = client.post(f"/reminders/{made['id']}/restore")
    assert deleted.status_code in (200, 204)
    assert restored.status_code == 200
    row = session.get(Reminder, made["id"])
    assert (row.kind, row.location) == ("event", "The Corner Cafe")
