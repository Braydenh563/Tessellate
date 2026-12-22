"""An event moves whole (L-general-4723, 4724), and the calendar gets the days a repeat falls on (L-general-4711)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests._clock import pin_clock
from tessellate.ai import event_times

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _event(client, **over):
    body = {"text": "Conference", "due_at": "2026-12-22T09:00:00Z", "kind": "event", "end_at": "2026-12-22T12:00:00Z", **over}
    made = client.post("/reminders", json=body)
    assert made.status_code == 201, made.text
    return made.json()


def _window(client, start: str, end: str, **over):
    got = client.get("/timeline", params={"scale": "day", "start": f"{start}T00:00:00Z", "end": f"{end}T23:59:59Z", "also": "true", **over})
    assert got.status_code == 200, got.text
    return got.json()


def test_a_later_start_alone_takes_the_end_with_it_and_back(client):
    made = _event(client)
    later = client.put(f"/reminders/{made['id']}", json={"due_at": "2026-12-22T14:00:00Z"})
    assert later.status_code == 200, later.text
    assert later.json()["end_at"].startswith("2026-12-22T17:00")
    back = client.put(f"/reminders/{made['id']}", json={"due_at": made["due_at"], "restore": True}).json()
    assert back["end_at"].startswith("2026-12-22T12:00")


def test_an_end_sent_with_the_start_is_the_end(client):
    made = _event(client)
    out = client.put(f"/reminders/{made['id']}", json={"due_at": "2026-12-22T14:00:00Z", "end_at": "2026-12-22T15:00:00Z"}).json()
    assert out["end_at"].startswith("2026-12-22T15:00")


def test_done_on_a_repeating_event_rolls_both_ends(client):
    made = _event(client, recurring="weekly")
    out = client.post(f"/reminders/{made['id']}/complete").json()
    assert (out["due_at"][:16], out["end_at"][:16]) == ("2026-12-29T09:00", "2026-12-29T12:00")


def test_length_is_kept_on_the_wall_clock_over_a_clock_change():
    from zoneinfo import ZoneInfo

    london = ZoneInfo("Europe/London")
    #: 28 March 2027, 01:00 becomes 02:00: midnight to 23:59 is 23 hours that day.
    start, end = datetime(2027, 3, 27, 0, 0), datetime(2027, 3, 27, 23, 59)
    moved = event_times.moved_end(start, end, datetime(2027, 3, 28, 0, 0), london)
    assert event_times.wall(moved, london) == datetime(2027, 3, 28, 23, 59)


def test_a_repeat_is_on_every_day_it_falls_and_the_real_one_is_first(client):
    client.post("/reminders", json={"text": "Water plants", "due_at": "2026-12-21T08:00:00Z", "recurring": "daily"})
    out = _window(client, "2026-12-21", "2026-12-27")
    assert [r["at"][:10] for r in out["rows"]] == ["2026-12-21"]
    assert [r["at"][:16] for r in out["coming"]] == [f"2026-12-{d}T08:00" for d in range(22, 28)]
    assert all(r["repeat"] and r["id"] == out["rows"][0]["id"] for r in out["coming"])
    assert len({r["key"] for r in out["coming"]}) == 6
    # Weeks on, where the row itself is not in the window; and not in the feed, which lists what is stored.
    assert len(_window(client, "2027-02-01", "2027-02-07")["coming"]) == 7
    assert _window(client, "2026-12-21", "2026-12-27", also="false")["coming"] == []


def test_a_done_repeat_draws_nothing_more(client):
    made = client.post("/reminders", json={"text": "Old", "due_at": "2026-12-21T08:00:00Z", "recurring": "none"}).json()
    client.put(f"/reminders/{made['id']}", json={"done": True})
    assert _window(client, "2026-12-21", "2026-12-27")["coming"] == []


def test_a_repeating_event_keeps_its_length_on_each_day(client):
    _event(client, recurring="weekly")
    row, = _window(client, "2026-12-28", "2027-01-03")["coming"]
    assert (row["at"][:16], row["end_at"][:16], row["until"]) == ("2026-12-29T09:00", "2026-12-29T12:00", None)


def test_an_event_begun_before_the_window_is_in_it(client):
    _event(client, end_at="2026-12-29T12:00:00Z")
    row, = _window(client, "2026-12-28", "2027-01-03")["coming"]
    assert row["until"] == "2026-12-29" and not row.get("repeat")


def test_an_event_to_midnight_is_not_on_the_next_day(client):
    _event(client, due_at="2026-12-22T20:00:00Z", end_at="2026-12-23T00:00:00Z")
    assert _window(client, "2026-12-21", "2026-12-27")["rows"][0]["until"] is None


@pytest.mark.parametrize(("start", "end", "whole", "last"), [
    ((30, 0, 0), (30, 23, 59), True, 30),
    ((30, 0, 0), (31, 0, 0), True, 31),  # a calendar file's last day is stored as its midnight
    ((30, 9, 0), (30, 17, 0), False, 30),
    ((30, 20, 0), (31, 0, 0), False, 30),
    ((30, 20, 0), (31, 2, 0), False, 31),
])
def test_whole_days(start, end, whole, last):
    a, b = (datetime(2026, 12, *x) for x in (start, end))
    assert (event_times.whole_day(a, b), event_times.last_day(a, b).day) == (whole, last)
    assert event_times.rings(a, b).hour == (9 if whole else a.hour)


def test_whole_days_leave_as_days_and_come_back_the_same(client):
    made = _event(client, text="Trip", due_at="2026-12-30T00:00:00Z", end_at="2027-01-02T23:59:00Z")
    file = client.get(f"/reminders/{made['id']}/export.ics").text
    assert "DTSTART;VALUE=DATE:20261230" in file and "DTEND;VALUE=DATE:20270103" in file
    from tessellate.core import ics_import

    back, = ics_import.read(file).events
    assert (back.due_at, back.event_end) == (datetime(2026, 12, 30), datetime(2027, 1, 2, 23, 59))


def test_a_whole_day_rings_in_the_morning(session):
    from types import SimpleNamespace

    from tessellate.core import reminder_notifier

    day = SimpleNamespace(id=1, due_at=datetime(2026, 12, 30), end_at=datetime(2026, 12, 30, 23, 59), alert_minutes=None)
    assert reminder_notifier._times(day)[0][1] == datetime(2026, 12, 30, 9)


def test_one_reminder_is_read_by_its_id(client):
    made = _event(client, location="Town hall")
    got = client.get(f"/reminders/{made['id']}")
    assert got.status_code == 200 and got.json()["location"] == "Town hall"
    assert client.get("/reminders/999999").status_code == 404


def test_more_repeats_cost_no_more_statements(client, session):
    """The coming days are one read and the spaces' names one more, however many reminders repeat."""
    from tests.test_timeline_query_count import _statements

    def count() -> int:
        return len(_statements(session, lambda: _window(client, "2026-12-21", "2026-12-27")))

    client.post("/reminders", json={"text": "Water plants", "due_at": "2026-12-21T08:00:00Z", "recurring": "daily"})
    one = count()
    for n in range(5):
        client.post("/reminders", json={"text": f"Chore {n}", "due_at": "2026-12-21T08:00:00Z", "recurring": "weekly"})
    assert count() == one


def test_a_repeating_event_running_into_the_window_is_there_as_itself_and_on_its_coming_days(client):
    _event(client, due_at="2026-12-20T20:00:00Z", end_at="2026-12-21T02:00:00Z", recurring="daily")
    coming = _window(client, "2026-12-21", "2026-12-23")["coming"]
    assert [(r["at"][:10], bool(r.get("repeat"))) for r in coming][:2] == [("2026-12-20", False), ("2026-12-21", True)]
