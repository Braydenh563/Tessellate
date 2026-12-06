"""L-chat-303 and L-chat-304: a list that repeats (daily, weekly, monthly) rolls over lazily on read, and a goal has a term.
The day is pinned (`tests._clock.pin_clock`); the roll happens when the list is next read, with no background job."""

from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest

from tessellate.core.database_manager import DatabaseManager
from tests._clock import pin_clock

WED = datetime(2026, 12, 2, 9, 0)


def _make(client, **body):
    r = client.post("/goals", json={"title": "Chores", "kind": "list", **body})
    assert r.status_code == 201, r.text
    return r.json()


def _tick_all(client, made):
    for item in made["items"]:
        r = client.patch(f"/goals/{made['id']}/items/{item['id']}", json={"done": True})
        assert r.status_code == 200, r.text


def _one(client, goal_id):
    return next(g for g in client.get("/goals?state=all").json()["goals"] if g["id"] == goal_id)


@pytest.fixture
def day(monkeypatch):
    def move(when: datetime) -> None:
        pin_clock(monkeypatch, when)

    move(WED)
    return move


def test_a_repeating_list_keeps_its_ticks_inside_the_period(client, day):
    made = _make(client, repeat="weekly", items=[{"text": "Bins"}, {"text": "Laundry"}])
    assert made["repeat"] == "weekly" and made["period_start"] == "2026-11-30"
    _tick_all(client, made)
    day(datetime(2026, 12, 6, 23, 0))  # Sunday, same week
    assert _one(client, made["id"])["progress"]["done"] == 2


def test_a_weekly_list_rolls_over_on_monday_clears_ticks_and_keeps_the_week(client, day):
    made = _make(client, repeat="weekly", items=[{"text": "Bins"}, {"text": "Laundry"}, {"text": "Hoover"}])
    first = made["items"][0]["id"]
    r = client.patch(f"/goals/{made['id']}/items/{first}", json={"done": True})
    assert r.status_code == 200
    day(datetime(2026, 12, 7, 8, 0))
    now = _one(client, made["id"])
    assert now["progress"] == {"total": 3, "done": 0, "percent": 0}, "ticks clear and every line carries over"
    assert [i["text"] for i in now["items"]] == ["Bins", "Laundry", "Hoover"]
    assert now["period_start"] == "2026-12-07" and now["periods"] == 1
    gid = made["id"]
    past = client.get(f"/goals/{gid}/history").json()["periods"]
    assert past[0]["start"] == "2026-11-30" and past[0]["done"] == 1 and past[0]["total"] == 3
    assert [i["done"] for i in past[0]["items"]] == [True, False, False]


def test_a_daily_list_rolls_each_day_and_a_monthly_one_each_month(client, day):
    daily = _make(client, title="Morning", repeat="daily", items=[{"text": "Stretch"}])
    monthly = _make(client, title="Admin", repeat="monthly", items=[{"text": "Invoices"}])
    _tick_all(client, daily)
    _tick_all(client, monthly)
    day(datetime(2026, 12, 3, 7, 0))
    assert _one(client, daily["id"])["progress"]["done"] == 0
    assert _one(client, monthly["id"])["progress"]["done"] == 1, "the month has not ended"
    day(datetime(2027, 1, 1, 7, 0))
    assert _one(client, monthly["id"])["progress"]["done"] == 0
    assert _one(client, monthly["id"])["period_start"] == "2027-01-01"


def test_several_missed_periods_are_one_history_row(client, day):
    made = _make(client, repeat="daily", items=[{"text": "Walk"}])
    day(datetime(2026, 12, 20, 7, 0))
    assert _one(client, made["id"])["periods"] == 1


def test_a_read_after_the_roll_does_not_roll_again(client, day):
    made = _make(client, repeat="daily", items=[{"text": "Walk"}])
    day(datetime(2026, 12, 3, 7, 0))
    _one(client, made["id"])
    assert _one(client, made["id"])["periods"] == 1


def test_a_tick_on_a_new_day_lands_in_the_new_period(client, day):
    made = _make(client, repeat="daily", items=[{"text": "Walk"}])
    _tick_all(client, made)
    day(datetime(2026, 12, 3, 7, 0))
    r = client.patch(f"/goals/{made['id']}/items/{made['items'][0]['id']}", json={"done": True})
    assert r.status_code == 200
    assert r.json()["progress"]["done"] == 1 and r.json()["periods"] == 1


def test_repeat_is_set_and_cleared_on_a_list_and_refused_on_a_goal(client, day):
    plain = _make(client)
    r = client.patch(f"/goals/{plain['id']}", json={"repeat": "monthly"})
    assert r.status_code == 200 and r.json()["repeat"] == "monthly" and r.json()["period_start"] == "2026-12-01"
    r = client.patch(f"/goals/{plain['id']}", json={"repeat": ""})
    assert r.status_code == 200 and r.json()["repeat"] == "" and r.json()["period_start"] == ""
    r = client.post("/goals", json={"title": "Marathon", "kind": "goal", "repeat": "daily"})
    assert r.status_code == 422
    r = client.patch(f"/goals/{plain['id']}", json={"repeat": "yearly"})
    assert r.status_code == 422


def test_a_list_that_stops_repeating_stops_rolling(client, day):
    made = _make(client, repeat="daily", items=[{"text": "Walk"}])
    _tick_all(client, made)
    r = client.patch(f"/goals/{made['id']}", json={"repeat": ""})
    assert r.status_code == 200
    day(datetime(2026, 12, 9, 7, 0))
    assert _one(client, made["id"])["progress"]["done"] == 1


def test_a_goal_has_a_term_set_shown_and_filtered(client, day):
    long_ = client.post("/goals", json={"title": "Learn Greek", "term": "long"}).json()
    short = client.post("/goals", json={"title": "Pay tax", "term": "short"}).json()
    bare = client.post("/goals", json={"title": "Tidy desk"}).json()
    assert long_["term"] == "long" and bare["term"] == ""
    r = client.get("/goals?term=long")
    assert [g["id"] for g in r.json()["goals"]] == [long_["id"]]
    r = client.get("/goals?term=none")
    assert [g["id"] for g in r.json()["goals"]] == [bare["id"]]
    r = client.patch(f"/goals/{short['id']}", json={"term": "someday"})
    assert r.status_code == 200 and r.json()["term"] == "someday"
    r = client.patch(f"/goals/{short['id']}", json={"term": "forever"})
    assert r.status_code == 422
    r = client.get("/goals?term=forever")
    assert r.status_code == 422


def test_a_term_may_be_said_the_way_it_is_spoken(client):
    r = client.post("/goals", json={"title": "Retire", "term": "Long term"})
    assert r.status_code == 201 and r.json()["term"] == "long"


def test_an_older_notebook_gains_the_columns_on_its_next_start(tmp_path):
    path = tmp_path / "old.db"
    DatabaseManager(path).engine.dispose()
    conn = sqlite3.connect(str(path))
    conn.executescript("ALTER TABLE goals DROP COLUMN term; ALTER TABLE goals DROP COLUMN repeat; ALTER TABLE goals DROP COLUMN period_start; ALTER TABLE goals DROP COLUMN history;")
    conn.commit()
    conn.close()
    DatabaseManager(path).engine.dispose()
    conn = sqlite3.connect(str(path))
    try:
        names = {row[1] for row in conn.execute("PRAGMA table_info(goals)")}
    finally:
        conn.close()
    assert {"term", "repeat", "period_start", "history"} <= names
