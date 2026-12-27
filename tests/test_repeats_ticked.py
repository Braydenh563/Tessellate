"""L-general-10052: Done said nothing of a repeat ticked and rolled on ("Nothing completed yet.")."""

from datetime import timedelta

import pytest
from tessellate.core import database
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _pinned(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)



def _make(client, text="Bins go out", recurring="weekly"):
    due = (database.utcnow().replace(microsecond=0, tzinfo=None) + timedelta(days=1)).isoformat() + "+00:00"
    return client.post("/reminders", json={"text": text, "due_at": due, "recurring": recurring}).json()


def _ticked(client):
    return client.get("/reminders/ticked").json()


def test_a_ticked_repeat_is_listed_with_its_next_time(client):
    made = _make(client)
    assert _ticked(client) == []
    rolled = client.post(f"/reminders/{made['id']}/complete").json()
    [one] = _ticked(client)
    assert (one["id"], one["text"], one["due_at"]) == (made["id"], "Bins go out", rolled["due_at"])
    assert one["ticked_at"] and one["done"] is False
    assert client.get("/reminders?only_done=true").json() == []  # it is still open, and not counted as finished


def test_a_single_one_is_not_a_repeat(client):
    made = _make(client, recurring="none")
    client.post(f"/reminders/{made['id']}/complete")
    assert _ticked(client) == []


def test_undoing_the_tick_takes_it_off_and_two_ticks_are_one_row(client):
    made = _make(client)
    first = client.post(f"/reminders/{made['id']}/complete").json()
    client.post(f"/reminders/{made['id']}/complete")
    assert len(_ticked(client)) == 1
    client.put(f"/reminders/{made['id']}", json={"due_at": first["due_at"], "restore": True})
    assert len(_ticked(client)) == 1  # the first tick still stands
    client.put(f"/reminders/{made['id']}", json={"due_at": made["due_at"], "restore": True})
    assert _ticked(client) == []


def test_a_binned_one_is_not_listed(client):
    made = _make(client)
    client.post(f"/reminders/{made['id']}/complete")
    client.delete(f"/reminders/{made['id']}")
    assert _ticked(client) == []


def test_a_private_notes_repeat_is_still_listed_and_the_log_keeps_no_words(client, session, unlocked_vault):
    note = client.post("/entries", json={"content": "Take the tablets", "private": True}).json()
    assert note["is_private"]
    made = _make(client, text="Take the tablets")
    client.put(f"/reminders/{made['id']}", json={"entry_id": note["id"]})
    client.post(f"/reminders/{made['id']}/complete")
    assert [r["id"] for r in _ticked(client)] == [made["id"]]
    rows = session.query(database.AuditLog).filter_by(entity_type="reminder", entity_id=made["id"]).all()
    assert all(set(row.payload or {}) <= {"ticked_from"} and "tablets" not in (row.detail or "") for row in rows if row.action == "edited")
