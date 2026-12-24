"""A reminder at the calendar's last year is refused in plain words, never a server error.

Found by driving the API: a due time of 9999-12-31 with an offset west of UTC
has no UTC instant (it is in year 10000), and the store failed binding it; a
monthly repeat due in December 9999 failed rolling on to January 10000.
"""

from __future__ import annotations

import pytest

from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.mark.parametrize("due", ["9999-12-31T23:59:59-12:00", "9999-12-31T20:00:00-05:00"])
def test_a_due_time_past_the_last_utc_instant_is_refused(client, due):
    response = client.post("/reminders", json={"text": "far", "due_at": due})
    assert response.status_code == 422
    assert "calendar" in response.json()["detail"]
    assert client.get("/reminders").json() == []


def test_an_edit_to_such_a_time_is_refused_and_changes_nothing(client):
    made = client.post("/reminders", json={"text": "ok", "due_at": "2030-01-01T10:00:00Z"}).json()
    response = client.put(f"/reminders/{made['id']}", json={"due_at": "9999-12-31T23:59:59-12:00"})
    assert response.status_code == 422
    assert "calendar" in response.json()["detail"]
    assert client.get("/reminders").json()[0]["due_at"] == made["due_at"]


@pytest.mark.parametrize("repeat, due", [("monthly", "9999-12-15T10:00:00Z"), ("daily", "9999-12-31T10:00:00Z"), ("weekly", "9999-12-28T10:00:00Z")])
def test_a_repeat_with_no_later_date_is_refused_and_stays_as_it_was(client, repeat, due):
    made = client.post("/reminders", json={"text": "last", "due_at": due, "recurring": repeat}).json()
    response = client.post(f"/reminders/{made['id']}/complete")
    assert response.status_code == 422
    assert "calendar" in response.json()["detail"]
    now = client.get("/reminders").json()[0]
    assert (now["due_at"], now["done"], now["recurring"]) == (made["due_at"], False, repeat)
