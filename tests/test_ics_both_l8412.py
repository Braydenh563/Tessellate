"""The calendar file's two halves together: a repeat that passes over holidays, with a day skipped and a time moved,
written in the person's zone (or with none) and read back; and month ends, walked by `dateutil` as another calendar
walks them (L-general-8412)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from dateutil import rrule

from tessellate.ai import event_times, recognise_reminders
from tessellate.api import reminder_calendar
from tessellate.core import deps
from tessellate.core.database import Reminder

from tests._clock import SUITE_NOW, pin_clock

LONDON = ZoneInfo("Europe/London")


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _make(client, **body) -> int:
    made = client.post("/reminders", json={"text": "Choir", **body})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _export(client) -> str:
    return client.get("/reminders/export.ics").text.replace("\r\n ", "")


def _up(client, body: str, offset: int = 60) -> dict:
    answer = client.post("/reminders/import.ics", files={"file": ("c.ics", body.encode(), "text/calendar")}, data={"tz_offset_minutes": str(offset)})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _wipe(client) -> None:
    for row in client.get("/reminders").json():
        client.delete(f"/reminders/{row['id']}")


def _rows(client, session) -> list[tuple]:
    session.expire_all()
    ids = [row["id"] for row in client.get("/reminders").json()]
    rows = [session.get(Reminder, row_id) for row_id in ids]
    return sorted((f"{r.due_at:%Y-%m-%d %H:%M}", r.recurring, r.repeat_day or 0, r.skip_dates or "", r.kind) for r in rows)


def _series(body: str) -> list[str]:
    """The lines of the one event with a rule."""
    events = [event.split("\r\n") for event in body.split("BEGIN:VEVENT")[1:]]
    (event,) = [lines for lines in events if any(line.startswith("RRULE:") for line in lines)]
    return event


def _named(lines: list[str], name: str) -> list[str]:
    return [line for line in lines if line.split(":")[0].split(";")[0] == name]


def test_a_holiday_repeat_with_a_skipped_and_a_moved_day_comes_back_across_a_clock_change(client, session):
    deps.get_config().set_preference("timezone", "Europe/London")
    rule = "FREQ=WEEKLY;BYDAY=MO;HOLIDAYS=GB-ENG"
    series = _make(client, due_at="2026-08-03T17:00:00+00:00", recurring=rule)
    _make(client, due_at="2026-08-25T19:00:00+00:00")
    session.get(Reminder, series).skip_dates = event_times.kept_skips({date(2026, 8, 17): "", date(2026, 8, 24): "20260825T190000Z"})
    session.commit()
    before = _rows(client, session)
    body = _export(client)
    lines = _series(body)
    assert "BEGIN:VTIMEZONE" in body and "DTSTART;TZID=Europe/London:20260803T180000" in lines
    (excluded,) = _named(lines, "EXDATE")
    days = excluded.partition(":")[2].split(",")
    assert excluded.startswith("EXDATE;TZID=Europe/London:") and len(days) == len(set(days))
    #: The skipped day and the August bank holiday; the moved day is its own event, not excluded as well.
    assert {"20260817T180000", "20260831T180000"} <= set(days) and "20260824T180000" not in days
    assert "RECURRENCE-ID;TZID=Europe/London:20260824T180000" in body
    for wipe in (False, True):
        if wipe:
            _wipe(client)
        _up(client, body)
        assert _rows(client, session) == before
    row = next(r for r in client.get("/reminders").json() if r["recurring"] == rule)
    ticked = [client.post(f"/reminders/{row['id']}/complete?tz_offset_minutes=60").json()["due_at"][:16] for _ in range(10)]
    assert ticked[:2] == ["2026-08-10T17:00", "2026-09-07T17:00"]
    assert ticked[-1] == "2026-11-02T18:00"  # six in the evening still, after the clocks go back


def test_with_no_zone_known_every_time_is_a_clock_time_alone(client, session, monkeypatch):
    monkeypatch.setattr(reminder_calendar.os.path, "realpath", lambda _path: "/usr/share/zoneinfo/Etc/UTC")
    series = _make(client, due_at="2026-08-03T18:00:00+00:00", recurring="FREQ=WEEKLY;BYDAY=MO;UNTIL=20261231")
    session.get(Reminder, series).skip_dates = event_times.kept_skips({date(2026, 8, 17): ""})
    session.commit()
    before = _rows(client, session)
    body = _export(client)
    lines = _series(body)
    assert "TZID" not in body and "DTSTART:20260803T180000" in lines and "EXDATE:20260817T180000" in lines
    assert "RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20261231T235959" in lines
    _wipe(client)
    _up(client, body, offset=0)
    assert _rows(client, session) == before


def test_a_whole_day_holiday_repeat_is_written_as_days_and_comes_back(client, session):
    deps.get_config().set_preference("timezone", "Europe/London")
    rule = "FREQ=WEEKLY;BYDAY=MO;HOLIDAYS=GB-ENG;UNTIL=20261012"
    series = _make(client, due_at="2026-08-02T23:00:00+00:00", end_at="2026-08-03T22:59:00+00:00", kind="event", recurring=rule)
    session.get(Reminder, series).skip_dates = event_times.kept_skips({date(2026, 8, 17): ""})
    session.commit()
    before = _rows(client, session)
    body = _export(client)
    lines = _series(body)
    assert "DTSTART;VALUE=DATE:20260803" in lines and "RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20261012" in lines
    assert _named(lines, "EXDATE") == ["EXDATE;VALUE=DATE:20260817,20260831"]
    _wipe(client)
    _up(client, body)
    assert _rows(client, session) == before


@pytest.mark.parametrize(
    "due,rule",
    [
        ("2026-12-31T09:00:00+00:00", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;HOLIDAYS=GB-ENG"),
        ("2026-09-07T08:00:00+00:00", "FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11,12"),
        ("2027-01-31T09:00:00+00:00", "FREQ=MONTHLY;BYMONTHDAY=31;BYMONTH=1,2,3,4,5,6,7,9,10,11,12"),
        ("2026-08-31T08:00:00+00:00", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1"),
    ],
)
def test_a_rule_no_other_calendar_can_word_comes_back_as_it_was(client, session, due, rule):
    deps.get_config().set_preference("timezone", "Europe/London")
    _make(client, due_at=due, recurring=rule)
    before = _rows(client, session)
    body = _export(client)
    for wipe in (False, True):
        if wipe:
            _wipe(client)
        report = _up(client, body)
        assert not report["once"] and _rows(client, session) == before


def test_a_rule_changed_in_the_other_calendar_is_read_as_that_calendar_says_it(client, session):
    deps.get_config().set_preference("timezone", "Europe/London")
    _make(client, due_at="2026-09-07T08:00:00+00:00", recurring="FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11,12")
    body = _export(client).replace("RRULE:FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11,12\r\nX-", "RRULE:FREQ=WEEKLY;BYDAY=MO\r\nX-", 1)
    _up(client, body)
    assert [row["recurring"] for row in client.get("/reminders").json()] == ["weekly"]


@pytest.mark.parametrize(
    "due,rule",
    [
        ((2027, 1, 29), "monthly"),
        ((2027, 1, 30), "monthly"),
        ((2027, 1, 31), "monthly"),
        ((2027, 1, 31), "FREQ=MONTHLY;BYMONTHDAY=31"),
        ((2028, 2, 29), "FREQ=YEARLY"),
    ],
)
def test_a_month_end_falls_on_the_apps_days_in_another_calendar_for_four_years(client, session, due, rule):
    deps.get_config().set_preference("timezone", "Europe/London")
    start = datetime(*due, 9, tzinfo=timezone.utc)
    _make(client, due_at=start.isoformat(), recurring=rule)
    before = _rows(client, session)
    body = _export(client)
    written = _named(_series(body), "RRULE")[0].partition(":")[2]
    wall = start.astimezone(LONDON).replace(tzinfo=None)
    until = wall + timedelta(days=4 * 366)
    theirs = [at.date() for at in rrule.rrulestr(written, dtstart=wall).between(wall, until, inc=True)]
    ours, at = [], wall
    while at <= until:
        ours.append(at.date())
        at = recognise_reminders.next_occurrence(rule, at, wall.day)
    assert theirs == ours and len(ours) > 4
    _wipe(client)
    _up(client, body)
    assert [(row[1], row[0][:10]) for row in _rows(client, session)] == [(before[0][1], before[0][0][:10])]
