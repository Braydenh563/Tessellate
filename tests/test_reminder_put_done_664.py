"""L-general-664: `PUT /reminders/{id}` with `done: true` rolls a repeating reminder on, as `/complete` does."""

from __future__ import annotations

from tests._clock import SUITE_NOW, pin_clock


def _make(client, recurring: str) -> dict:
    due = (SUITE_NOW.replace(tzinfo=None)).isoformat()
    r = client.post("/reminders", json={"text": "water the plants", "due_at": due, "recurring": recurring, "restore": True})
    assert r.status_code in (200, 201), r.text
    return r.json()


def test_done_by_put_rolls_a_daily_reminder_to_its_next_time(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    made = _make(client, "daily")
    got = client.put(f"/reminders/{made['id']}", json={"done": True})
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["done"] is False and body["due_at"][:16] > made["due_at"][:16], body


def test_done_by_put_still_ends_a_one_off_reminder(client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    made = _make(client, "none")
    body = client.put(f"/reminders/{made['id']}", json={"done": True}).json()
    assert body["done"] is True and body["due_at"][:16] == made["due_at"][:16], body
