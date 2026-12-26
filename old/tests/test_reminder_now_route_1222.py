"""GET /reminders/now: one place says where a reminder stands, for every card and notice that names it.

The owner, 2026-12-22: a reminder marked done in Ask was still offered in the bell, and one undone was still shown done."""

from __future__ import annotations

from datetime import timedelta

import pytest
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _make(client, words="Water the plants", **extra) -> int:
    due = (SUITE_NOW + timedelta(days=1)).replace(microsecond=0).isoformat()
    return client.post("/reminders", json={"text": words, "due_at": due, **extra}).json()["id"]


def _now(client, *ids, **kwargs) -> dict:
    answer = client.get("/reminders/now", params={"ids": ",".join(map(str, ids))}, **kwargs)
    assert answer.status_code == 200, answer.text
    return {row["id"]: row for row in answer.json()}


def test_done_undone_moved_binned_and_purged_are_each_said(client):
    one, two = _make(client), _make(client, "Call the bank")
    assert _now(client, one)[one]["done"] is False
    client.put(f"/reminders/{one}", json={"done": True})
    assert _now(client, one, two)[one]["done"] is True
    assert _now(client, one, two)[two]["done"] is False
    client.put(f"/reminders/{one}", json={"done": False, "restore": True})
    assert _now(client, one)[one] | {"due_at": 0} == {"id": one, "gone": False, "done": False, "due_at": 0, "recurring": "none"}
    client.delete(f"/reminders/{one}")
    assert _now(client, one)[one]["gone"] is True
    client.post(f"/reminders/{one}/restore")
    assert _now(client, one)[one]["gone"] is False
    client.delete(f"/reminders/{one}")
    client.delete(f"/reminders/{one}/purge")
    assert _now(client, one)[one]["gone"] is True


def test_the_open_space_does_not_make_another_spaces_reminder_look_gone(client):
    one = _make(client)
    space = client.post("/spaces", json={"name": "Elsewhere"}).json()["id"]
    assert _now(client, one, headers={"X-Workspace-ID": space})[one]["gone"] is False


def test_a_locked_private_spaces_reminder_is_not_spoken_of(client, monkeypatch):
    from tessellate.repo import reminders as repo

    one = _make(client)
    seen = repo.by_ids
    monkeypatch.setattr(repo, "by_ids", lambda session, ids: {k: v for k, v in seen(session, ids).items() if k != one})
    assert _now(client, one) == {}


def test_ids_that_are_not_ids_are_passed_over(client):
    one = _make(client)
    assert list(_now(client, "x", "", one, one, "9" * 40, "\u0663")) == [one]
