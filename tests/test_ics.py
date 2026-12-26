"""ICS both ways for reminders (TIMELINE_PLAN section 9, decision 17, step 4).

The gate: a round trip of 20 reminders is equal, and an import with a bad
line reports it and keeps the rest. Plus what a calendar from elsewhere
sends: a floating time read on the reader's clock, a date with no time, a
zone by name, a repeat, an alarm and a completed status.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from tessellate.core import ics_import
import pytest
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)

FIELDS = ("text", "due_at", "priority", "recurring", "alert_minutes", "done")
REPEATS = ("none", "daily", "weekly", "monthly", "FREQ=WEEKLY;INTERVAL=2")


def _upload(client, body: str, tz: int = 0):
    return client.post(
        "/reminders/import.ics",
        files={"file": ("cal.ics", body.encode("utf-8"), "text/calendar")},
        data={"tz_offset_minutes": str(tz)},
    )


def _make_twenty(client) -> list[dict]:
    base = SUITE_NOW.replace(microsecond=0, second=0) + timedelta(days=2)
    made = []
    for i in range(20):
        body = {
            "text": f"Reminder {i}, with a comma; and a semicolon" if i % 3 == 0 else f"Reminder {i}",
            "due_at": (base + timedelta(hours=7 * i)).isoformat(),
            "priority": ("low", "normal", "high")[i % 3],
            "recurring": REPEATS[i % len(REPEATS)],
        }
        if i % 4 == 0:
            body["alert_minutes"] = 15 * (i + 1)
        response = client.post("/reminders", json=body)
        assert response.status_code == 201, response.text
        made.append(response.json())
    return made


def _rows(client) -> list[tuple]:
    rows = client.get("/reminders?limit=1000").json()
    return sorted(tuple(row[key] for key in FIELDS) for row in rows)


def test_a_round_trip_of_twenty_reminders_is_equal(client):
    _make_twenty(client)
    before = _rows(client)
    exported = client.get("/reminders/export.ics?include_done=true").text
    for row in client.get("/reminders?limit=1000").json():
        gone = client.delete(f"/reminders/{row['id']}")
        assert gone.status_code == 200
    left = client.get("/reminders?limit=1000").json()
    assert left == []
    report = _upload(client, exported).json()
    assert len(report["added"]) == 20 and report["updated"] == [] and report["skipped"] == []
    assert _rows(client) == before


def test_importing_its_own_export_twice_updates_rather_than_doubles(client):
    _make_twenty(client)
    exported = client.get("/reminders/export.ics").text
    report = _upload(client, exported).json()
    assert report["added"] == [] and len(report["updated"]) == 20
    assert len(client.get("/reminders?limit=1000").json()) == 20


def test_a_bad_line_is_reported_and_the_rest_kept(client):
    ahead = (SUITE_NOW + timedelta(days=3)).strftime("%Y%m%dT%H%M%SZ")
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "BEGIN:VEVENT", "SUMMARY:Good one", f"DTSTART:{ahead}", "END:VEVENT",
        "BEGIN:VEVENT", "SUMMARY:Broken start", "DTSTART:next tuesday-ish", "END:VEVENT",
        "BEGIN:VEVENT", f"DTSTART:{ahead}", "END:VEVENT",
        "BEGIN:VEVENT", "SUMMARY:Another good one", f"DTSTART:{ahead}", "END:VEVENT",
        "END:VCALENDAR", "",
    ])
    response = _upload(client, body)
    assert response.status_code == 200, response.text
    report = response.json()
    assert len(report["added"]) == 2
    reasons = [row["reason"] for row in report["skipped"]]
    assert len(reasons) == 2
    assert reasons[0].startswith("line 9:") and "not a date" in reasons[0]
    assert "no summary" in reasons[1]
    texts = sorted(row["text"] for row in client.get("/reminders").json())
    assert texts == ["Another good one", "Good one"]


def test_a_file_that_is_not_a_calendar_is_refused(client):
    assert _upload(client, "hello").status_code == 422


def test_a_past_one_off_is_skipped_but_a_completed_one_kept(client):
    body = "\r\n".join([
        "BEGIN:VCALENDAR",
        "BEGIN:VEVENT", "SUMMARY:Long gone", "DTSTART:20200101T090000Z", "END:VEVENT",
        "BEGIN:VEVENT", "SUMMARY:Done long ago", "DTSTART:20200101T090000Z", "STATUS:COMPLETED", "END:VEVENT",
        "END:VCALENDAR",
    ])
    report = _upload(client, body).json()
    assert len(report["added"]) == 1
    assert "already past" in report["skipped"][0]["reason"]


def test_what_another_calendar_sends_is_read():
    reading = ics_import.read(
        "\r\n".join([
            "BEGIN:VCALENDAR",
            "BEGIN:VEVENT", "SUMMARY:Floating", "DTSTART:20301005T140000", "PRIORITY:2",
            "BEGIN:VALARM", "TRIGGER:-PT1H30M", "END:VALARM", "END:VEVENT",
            "BEGIN:VEVENT", "SUMMARY:All day", "DTSTART;VALUE=DATE:20301006", "RRULE:FREQ=WEEKLY", "END:VEVENT",
            "BEGIN:VEVENT", "SUMMARY:Zoned", "DTSTART;TZID=Europe/Paris:20300706T100000",
            "BEGIN:VALARM", "TRIGGER:-P1D", "END:VALARM", "STATUS:COMPLETED", "END:VEVENT",
            "BEGIN:VEVENT", "SUMMARY:Folded summary that goes on",
            " and on", "DTSTART:20301007T080000Z", "PRIORITY:9", "END:VEVENT",
            "END:VCALENDAR",
        ]),
        tz_offset_minutes=120,
    )
    assert not reading.skipped
    floating, all_day, zoned, folded = reading.events
    assert floating.due_at == datetime(2030, 10, 5, 12, 0) and floating.priority == "high"
    assert floating.alert_minutes == 90
    assert all_day.due_at == datetime(2030, 10, 6, 7, 0) and all_day.recurring == "weekly"
    assert zoned.due_at == datetime(2030, 7, 6, 8, 0) and zoned.done and zoned.alert_minutes == 1440
    assert folded.text == "Folded summary that goes onand on" and folded.priority == "low"


def test_the_import_runs_off_the_event_loop():
    """Audit 1028 K17: a per-event query loop inside `async def` froze the server."""
    import inspect

    from tessellate.api import routes_reminders

    assert not inspect.iscoroutinefunction(routes_reminders.import_ics)


def test_description_place_and_people_come_in_from_a_calendar_l_general_1566(client):
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Planning", "DTSTART:20301005T140000Z",
        "DESCRIPTION:Bring the draft\\, please", "LOCATION:Room 4",
        'ATTENDEE;CN="Sam Lee":mailto:sam@example.com', "ATTENDEE:mailto:priya@example.com",
        "BEGIN:VALARM", "DESCRIPTION:alarm text", "TRIGGER:-PT10M", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR",
    ])
    assert _upload(client, body).status_code == 200
    got = next(r for r in client.get("/reminders").json() if r["text"] == "Planning")
    assert got["description"] == "Bring the draft, please" and got["location"] == "Room 4"
    assert got["people"] == ["Sam Lee", "priya"], got


def _event_ics(*lines: str) -> str:
    return "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", *lines, "END:VEVENT", "END:VCALENDAR"])


def _by_text(client, text: str) -> dict:
    return next(r for r in client.get("/reminders?limit=1000").json() if r["text"] == text)


def test_a_calendars_end_time_makes_an_event_l_timeline_1720(client):
    body = _event_ics("SUMMARY:Workshop", "DTSTART:20301005T140000Z", "DTEND:20301005T160000Z", "LOCATION:Hall B")
    assert _upload(client, body).status_code == 200
    got = _by_text(client, "Workshop")
    assert got["kind"] == "event" and got["end_at"].startswith("2030-10-05T16:00"), got
    assert got["location"] == "Hall B"


def test_no_end_or_an_end_at_the_start_stays_a_reminder_l_timeline_1720(client):
    for name, end in (("Call", None), ("Ping", "DTEND:20301005T140000Z")):
        lines = ["SUMMARY:" + name, "DTSTART:20301005T140000Z"] + ([end] if end else [])
        assert _upload(client, _event_ics(*lines)).status_code == 200
        got = _by_text(client, name)
        assert got["kind"] == "reminder" and got["end_at"] is None, got


def test_all_day_ends_are_exclusive_l_timeline_1720(client):
    one = _event_ics("SUMMARY:Holiday", "DTSTART;VALUE=DATE:20301005", "DTEND;VALUE=DATE:20301006")
    three = _event_ics("SUMMARY:Retreat", "DTSTART;VALUE=DATE:20301005", "DTEND;VALUE=DATE:20301008")
    for body in (one, three):
        assert _upload(client, body).status_code == 200
    assert _by_text(client, "Holiday")["kind"] == "reminder"
    retreat = _by_text(client, "Retreat")
    assert retreat["kind"] == "event" and retreat["end_at"].startswith("2030-10-07"), retreat


def test_a_round_trip_tells_a_real_end_from_the_stand_in_l_timeline_1720(client):
    start = (SUITE_NOW.replace(microsecond=0, second=0) + timedelta(days=3)).isoformat()
    short_end = (SUITE_NOW.replace(microsecond=0, second=0) + timedelta(days=3, minutes=15)).isoformat()
    for text, extra in (("Plain", {}), ("Stand-up", {"kind": "event", "end_at": short_end})):
        made = client.post("/reminders", json={"text": text, "due_at": start, **extra})
        assert made.status_code == 201, made.text
    exported = client.get("/reminders/export.ics").text
    for row in client.get("/reminders?limit=1000").json():
        client.delete(f"/reminders/{row['id']}")
    assert len(_upload(client, exported).json()["added"]) == 2
    assert _by_text(client, "Plain")["kind"] == "reminder"
    standup = _by_text(client, "Stand-up")
    assert standup["kind"] == "event" and standup["end_at"] is not None, standup
    # An export written before the kind was named: its own UID and the 15 minute stand-in read as a reminder.
    old = "\r\n".join(line for line in exported.split("\r\n") if not line.startswith("X-TESSELLATE-KIND"))
    for row in client.get("/reminders?limit=1000").json():
        client.delete(f"/reminders/{row['id']}")
    _upload(client, old)
    assert _by_text(client, "Plain")["kind"] == "reminder"


def test_a_task_apps_to_dos_come_in_by_the_day_they_are_due(client):
    due, start = SUITE_NOW + timedelta(days=3), SUITE_NOW + timedelta(days=1)
    stamp = "%Y%m%dT%H%M%SZ"
    todo = f"BEGIN:VTODO\r\nSUMMARY:Pay rent\r\nDUE:{due.strftime(stamp)}\r\nDTSTART:{start.strftime(stamp)}\r\nPRIORITY:1\r\nEND:VTODO\r\n"
    undated = "BEGIN:VTODO\r\nSUMMARY:Someday\r\nEND:VTODO\r\n"
    got = _upload(client, f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\n{todo}{undated}END:VCALENDAR\r\n").json()
    assert len(got["added"]) == 1 and "to-do has no due date" in got["skipped"][0]["reason"]
    row = _by_text(client, "Pay rent")
    assert datetime.fromisoformat(row["due_at"]).strftime(stamp) == due.strftime(stamp) and row["priority"] == "high"


def test_another_calendars_event_is_not_added_twice(client):
    start = (SUITE_NOW + timedelta(days=2)).strftime("%Y%m%dT%H%M%SZ")
    body = _event_ics("SUMMARY:Lunch", f"DTSTART:{start}", "UID:abc@example.org")
    first, again = _upload(client, body).json(), _upload(client, body).json()
    assert len(first["added"]) == 1
    assert not again["added"] and "already here" in again["skipped"][0]["reason"]


def test_an_import_is_in_the_activity_record_it_does_not_lock_out(client):
    """The record is written by another connection: with the import still unsaved it waited five seconds, then was lost."""
    from tessellate.core import jobruns

    start = (SUITE_NOW + timedelta(days=2)).strftime("%Y%m%dT%H%M%SZ")
    _upload(client, _event_ics("SUMMARY:Lunch", f"DTSTART:{start}"))
    assert any("Importing a calendar" in str(run) for run in jobruns.history())


def _series(rule: str, start: str = "20260105T090000Z", summary: str = "Team standup") -> str:
    return _event_ics(f"SUMMARY:{summary}", f"DTSTART:{start}", f"RRULE:{rule}")


@pytest.mark.parametrize(
    "rule,kept",
    [
        ("FREQ=WEEKLY;WKST=SU;BYDAY=MO", "weekly"),
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO;WKST=SU", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO"),
        ("FREQ=DAILY;INTERVAL=1;WKST=MO", "daily"),
        ("FREQ=WEEKLY;UNTIL=20301231T235959Z;BYDAY=MO", "FREQ=WEEKLY;BYDAY=MO;UNTIL=20301231"),
        ("FREQ=WEEKLY;COUNT=500;BYDAY=MO", "FREQ=WEEKLY;BYDAY=MO;UNTIL=20350730"),
        ("FREQ=MONTHLY;BYDAY=MO;BYSETPOS=1", "FREQ=MONTHLY;BYDAY=1MO"),
        ("FREQ=YEARLY;BYMONTH=1;BYMONTHDAY=5", "FREQ=YEARLY;BYMONTHDAY=5"),
    ],
)
def test_the_repeats_other_calendars_write_are_kept(client, rule, kept):
    report = _upload(client, _series(rule)).json()
    assert report["skipped"] == [] and len(report["added"]) == 1, report
    assert _by_text(client, "Team standup")["recurring"] == kept


def test_a_series_that_began_long_ago_comes_in_at_its_next_time(client):
    """Not as one overdue reminder that rings the moment it is imported."""
    _upload(client, _series("FREQ=WEEKLY;WKST=SU;BYDAY=MO"))
    due = datetime.fromisoformat(_by_text(client, "Team standup")["due_at"].replace("Z", "+00:00")).replace(tzinfo=None)
    now = SUITE_NOW.replace(tzinfo=None)
    assert now < due <= now + timedelta(days=7) and due.weekday() == 0 and due.hour == 9, due


def test_a_series_that_is_over_is_said_not_brought_in(client):
    report = _upload(client, _series("FREQ=WEEKLY;COUNT=3")).json()
    assert report["added"] == [] and "already over" in report["skipped"][0]["reason"], report


def test_a_repeat_that_cannot_be_kept_is_said(client):
    report = _upload(client, _series("FREQ=HOURLY", start="20300105T090000Z")).json()
    assert len(report["added"]) == 1
    assert "comes in once" in report["once"][0]["reason"], report


def test_a_series_already_here_stays_single_after_it_is_ticked_off(client):
    body = _series("FREQ=WEEKLY;WKST=SU;BYDAY=MO")
    first = _upload(client, body).json()
    client.post(f"/reminders/{first['added'][0]}/complete?tz_offset_minutes=0")
    again = _upload(client, body).json()
    assert again["added"] == [] and "already here" in again["skipped"][0]["reason"], again


def test_a_floating_time_keeps_its_clock_time_across_a_clock_change(client, monkeypatch):
    """Imported in summer, a January nine o'clock is still nine o'clock."""
    from zoneinfo import ZoneInfo

    from tessellate.core import config

    monkeypatch.setattr(config, "loaded_user_now", lambda: SUITE_NOW.astimezone(ZoneInfo("Europe/London")))
    _upload(client, _event_ics("SUMMARY:New year walk", "DTSTART:20310106T090000"), tz=60)
    assert _by_text(client, "New year walk")["due_at"].startswith("2031-01-06T09:00")


def test_a_repeat_leaves_at_its_clock_time_not_a_fixed_utc_one(client):
    """A weekly 9 o'clock written in UTC is 8 or 10 in another calendar once the clocks change."""
    client.put("/preferences", json={"timezone": "Europe/London"})
    for text, extra in (("Committee", {"recurring": "FREQ=WEEKLY;UNTIL=20301231"}), ("Once", {})):
        client.post("/reminders", json={"text": text, "due_at": "2030-07-01T08:00:00+00:00", **extra})
    body = client.get("/reminders/export.ics").text
    assert "DTSTART;TZID=Europe/London:20300701T090000\r\n" in body and "DTEND;TZID=Europe/London:20300701T091500\r\n" in body
    assert "RRULE:FREQ=WEEKLY;UNTIL=20301231T235959Z\r\n" in body  # a moment, as a start with a zone asks
    assert "DTSTART:20300701T080000Z\r\n" in body  # a one-off is a moment


@pytest.mark.parametrize(
    "recurring,day,written",
    [
        ("FREQ=MONTHLY;BYMONTHDAY=31", 31, "FREQ=MONTHLY;BYMONTHDAY=-1"),
        ("monthly", 31, "FREQ=MONTHLY;BYMONTHDAY=-1"),
        ("monthly", 30, "FREQ=MONTHLY;BYMONTHDAY=28,29,30;BYSETPOS=-1"),
    ],
)
def test_a_month_end_repeat_is_a_month_end_in_another_calendar(client, recurring, day, written):
    """This app uses a shorter month's last day; a plain "the 31st" skips those months elsewhere."""
    client.post("/reminders", json={"text": "Meter", "due_at": f"2030-07-{day}T12:00:00+00:00", "recurring": recurring})
    body = client.get("/reminders/export.ics").text
    assert f"RRULE:{written}\r\n" in body, body
    held = client.get("/reminders").json()[0]
    client.delete(f"/reminders/{held['id']}")
    _upload(client, body)
    #: The same repeat, however it is spelled: a "monthly" that began on the 31st comes back naming its day.
    assert _by_text(client, "Meter")["recurring"] in (recurring, f"FREQ=MONTHLY;BYMONTHDAY={day}")
