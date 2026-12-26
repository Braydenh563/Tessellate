"""A calendar's repeating events come in repeating, however the calendar spells the repeat.

Found by importing a file as Google writes one: a weekly class with an end came in as a single reminder with
nothing said, and a class begun two years ago was dropped as "already past"."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tessellate.core import ics_import, ics_repeat

NOW = datetime(2030, 10, 9, 0, 0, tzinfo=timezone.utc)  # a Wednesday
START = datetime(2030, 10, 8, 9, 30, tzinfo=timezone.utc)  # a Tuesday


@pytest.mark.parametrize(
    ("rule", "kept"),
    [
        ("FREQ=WEEKLY;BYDAY=TU", "weekly"),
        ("FREQ=WEEKLY;WKST=MO;UNTIL=20301231T125959Z;BYDAY=TU,TH", "FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20301231"),
        ("FREQ=WEEKLY;COUNT=3;INTERVAL=1;BYDAY=TU;WKST=SU", "FREQ=WEEKLY;UNTIL=20301022"),
        ("FREQ=WEEKLY;COUNT=1", "none"),
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;WKST=SU", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"),
        ("FREQ=YEARLY;BYMONTHDAY=8;BYMONTH=10", "FREQ=YEARLY"),
        ("FREQ=YEARLY;BYMONTH=10;BYDAY=2TU", "FREQ=YEARLY;BYDAY=2TU"),
        ("FREQ=MONTHLY;BYDAY=FR;BYSETPOS=-1", "FREQ=MONTHLY;BYDAY=-1FR"),
        ("FREQ=MONTHLY;BYDAY=+2TU", "FREQ=MONTHLY;BYDAY=2TU"),
        ("FREQ=MONTHLY;BYMONTHDAY=-1", "FREQ=MONTHLY;BYMONTHDAY=31"),
        ("FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
        ("FREQ=MONTHLY;BYDAY=TU", "weekly"),
        # What the store cannot say is never kept as something near it.
        ("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=1", None),
        ("FREQ=MONTHLY;BYMONTHDAY=1,15", None),
        ("FREQ=YEARLY;BYMONTH=3,9", None),
        ("FREQ=YEARLY;BYDAY=20MO", None),
        ("FREQ=HOURLY", None),
        ("nonsense", None),
    ],
)
def test_each_calendars_spelling_is_the_stores_own(rule, kept):
    assert ics_repeat.stored(rule, START) == kept


def _read(*lines: str, tz: int = 0) -> ics_import.IcsReading:
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Yoga", *lines, "END:VEVENT", "END:VCALENDAR", ""])
    return ics_import.read(body, tz, now=NOW)


def test_a_series_begun_long_ago_comes_in_at_its_next_time_on_its_own_clock():
    """09:30 in Sydney is 23:30 UTC in June and 22:30 in October: the clock kept is the event's."""
    [event] = _read("DTSTART;TZID=Australia/Sydney:20280606T093000", "DTEND;TZID=Australia/Sydney:20280606T103000", "RRULE:FREQ=WEEKLY;BYDAY=TU").events
    assert (event.due_at, event.recurring) == (datetime(2030, 10, 14, 22, 30), "weekly")
    assert event.end_at == datetime(2030, 10, 14, 23, 30)


def test_the_repeat_may_come_before_the_start():
    [event] = _read("RRULE:FREQ=WEEKLY;COUNT=2", "DTSTART:20301015T093000Z").events
    assert event.recurring == "FREQ=WEEKLY;UNTIL=20301022"


def test_an_ended_series_is_one_past_event():
    [event] = _read("DTSTART:20280606T093000Z", "RRULE:FREQ=WEEKLY;COUNT=3").events
    assert (event.due_at.year, event.recurring) == (2028, "none")


def test_a_repeat_that_cannot_be_kept_is_said(client):
    [event] = _read("DTSTART:20301015T093000Z", "RRULE:FREQ=HOURLY").events
    assert (event.recurring, event.once) == ("none", True)
    sent = _import(client, ("Ahead", "20991015T093000Z", "FREQ=HOURLY"), ("Gone", "20201015T093000Z", "FREQ=HOURLY"))
    assert [row["text"] for row in sent["once"]] == ["Ahead"], "one that did not come in is not said to be in"
    assert [(row["text"], "repeat" in row["reason"]) for row in sent["skipped"]] == [("Gone", True)]


def test_a_very_old_daily_series_is_not_walked_day_by_day(monkeypatch):
    steps = []
    real = ics_repeat.recognise_rules.next_occurrence
    monkeypatch.setattr(ics_repeat.recognise_rules, "next_occurrence", lambda *a: steps.append(1) or real(*a))
    found = ics_repeat.next_time("daily", datetime(1990, 1, 1, 9, tzinfo=timezone.utc), NOW)
    assert found == datetime(2030, 10, 9, 9, tzinfo=timezone.utc) and len(steps) < 4


def _import(client, *events: tuple[str, str, str]) -> dict:
    lines = ["BEGIN:VCALENDAR"]
    for text, start, rule in events:
        lines += ["BEGIN:VEVENT", f"SUMMARY:{text}", f"DTSTART:{start}", f"RRULE:{rule}", "END:VEVENT"]
    sent = client.post("/reminders/import.ics", files={"file": ("cal.ics", "\r\n".join([*lines, "END:VCALENDAR", ""]))})
    assert sent.status_code == 200, sent.text
    return sent.json()


def test_the_same_calendar_again_adds_nothing_and_two_classes_stay_two(client):
    classes = (("Yoga", "20200106T093000Z", "FREQ=WEEKLY;BYDAY=MO"), ("Yoga", "20200109T093000Z", "FREQ=WEEKLY;BYDAY=TH"))
    first = _import(client, *classes)
    assert len(first["added"]) == 2 and not first["skipped"]
    # Ticked off, the reminder has moved on a week: still the same series.
    done = client.put(f"/reminders/{first['added'][0]}", json={"done": True})
    assert done.status_code == 200, done.text
    again = _import(client, *classes)
    assert again["added"] == [] and len(again["skipped"]) == 2


def _file(*events: tuple[str, ...]) -> str:
    lines = ["BEGIN:VCALENDAR"]
    for event in events:
        lines += ["BEGIN:VEVENT", *event, "END:VEVENT"]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])


def _send(client, body: str, tz: int = 0) -> dict:
    sent = client.post("/reminders/import.ics", files={"file": ("cal.ics", body)}, data={"tz_offset_minutes": str(tz)})
    assert sent.status_code == 200, sent.text
    return sent.json()


@pytest.mark.parametrize(("rule", "one", "other"), [("FREQ=DAILY", "08", "20"), ("FREQ=WEEKLY;BYDAY=MO", "07", "18"), ("FREQ=MONTHLY", "09", "17")])
def test_two_times_of_day_are_two_series(client, rule, one, other):
    body = _file(*[("SUMMARY:Take pills", f"DTSTART:20990105T{hour}0000Z", f"RRULE:{rule}") for hour in (one, other)])
    assert len(_send(client, body)["added"]) == 2
    assert _send(client, body)["added"] == []


@pytest.mark.parametrize("zone", [";TZID=America/New_York", ""])
def test_the_same_file_after_the_clocks_change_adds_nothing(client, monkeypatch, zone):
    """A New York series read in July and again in December; then a UTC one whose reminder was rolled on in London."""
    from zoneinfo import ZoneInfo

    from tessellate.api import routes_reminders
    from tessellate.core import config
    from tessellate.repo import reminders as repo

    clock = [datetime(2030, 7, 1, tzinfo=timezone.utc)]
    for module in (routes_reminders, repo):
        monkeypatch.setattr(module, "utcnow", lambda: clock[0])
    monkeypatch.setattr(config, "loaded_user_now", lambda: clock[0].astimezone(ZoneInfo("Europe/London")))
    stamp = "20300107T090000" + ("" if zone else "Z")
    body = _file(("SUMMARY:Stand-up", f"DTSTART{zone}:{stamp}", "RRULE:FREQ=WEEKLY;BYDAY=MO"))
    [made] = _send(client, body, tz=60)["added"]
    clock[0] = datetime(2030, 12, 2, tzinfo=timezone.utc)
    assert _send(client, body, tz=0)["added"] == []
    done = client.put(f"/reminders/{made}", json={"done": True})
    assert done.status_code == 200, done.text
    assert _send(client, body, tz=0)["added"] == []


@pytest.mark.parametrize(
    ("start", "rule", "tz"),
    [
        ("20990105T090000Z", "FREQ=DAILY;INTERVAL=0", 0),
        ("20990105T090000Z", "FREQ=DAILY;INTERVAL=-2", 0),
        ("20990105T090000Z", "FREQ=DAILY;UNTIL=99991231T235959Z", 600),
        ("00010101T000000Z", "FREQ=DAILY", -300),
        ("00010101T000000", "FREQ=DAILY", 600),
        ("99991231T230000Z", "FREQ=DAILY", 600),
        ("99991231T230000Z", "FREQ=DAILY;COUNT=5", 0),
        ("20990105T090000Z", "FREQ=YEARLY;INTERVAL=99;COUNT=5000", 0),
    ],
)
def test_one_bad_event_never_fails_the_others(client, start, rule, tz):
    body = _file(("SUMMARY:Bad", f"DTSTART:{start}", f"RRULE:{rule}"), ("SUMMARY:Good", "DTSTART:20990105T090000Z"))
    sent = _send(client, body, tz=tz)
    texts = {client.get(f"/reminders/{row}").json()["text"] for row in sent["added"]}
    assert "Good" in texts
    assert "Bad" in texts or [row["text"] for row in sent["skipped"]] == ["Bad"]


def test_an_interval_of_none_is_once_and_a_far_last_day_is_no_end():
    assert ics_repeat.stored("FREQ=DAILY;INTERVAL=0", START) is None
    sydney = START.astimezone(timezone(timedelta(hours=10)))
    assert ics_repeat.stored("FREQ=DAILY;UNTIL=99991231T235959Z", sydney) == "daily"


@pytest.mark.parametrize(
    ("rule", "kept"),
    [
        ("FREQ=WEEKLY;BYDAY=MO,TH", "FREQ=WEEKLY;BYDAY=TU,FR"),
        ("FREQ=WEEKLY;BYDAY=MO,TH;UNTIL=20320301T045959Z", "FREQ=WEEKLY;BYDAY=TU,FR;UNTIL=20320301"),
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TH", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,FR"),
    ],
)
def test_weekdays_are_kept_as_the_readers_days(rule, kept):
    [event] = _read("DTSTART;TZID=America/New_York:20270104T220000", f"RRULE:{rule}", tz=60).events
    assert (event.recurring, event.once) == (kept, False)


@pytest.mark.parametrize(
    ("start", "rule"),
    [
        ("20270111T220000", "FREQ=MONTHLY;BYDAY=2MO"),
        ("20270129T220000", "FREQ=MONTHLY;BYMONTHDAY=29"),
        ("20270131T220000", "FREQ=MONTHLY"),
        ("20270104T220000", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,SU"),
    ],
)
def test_a_day_that_cannot_be_shifted_is_one_time_at_the_next(start, rule):
    [event] = _read(f"DTSTART;TZID=America/New_York:{start}", f"RRULE:{rule}", tz=60).events
    assert (event.recurring, event.once) == ("none", True)
    assert event.due_at > datetime(2030, 10, 8)


def test_a_utc_series_has_its_weekdays_in_utc():
    [event] = _read("DTSTART:20270104T230000Z", "RRULE:FREQ=WEEKLY;BYDAY=MO,TH", tz=600).events
    assert event.recurring == "FREQ=WEEKLY;BYDAY=TU,FR"


def test_done_rolls_a_shifted_series_to_the_right_day(client, monkeypatch):
    from tessellate.api import routes_reminders
    from tessellate.repo import reminders as repo

    for module in (routes_reminders, repo):
        monkeypatch.setattr(module, "utcnow", lambda: datetime(2027, 1, 1, tzinfo=timezone.utc))
    body = _file(("SUMMARY:Call", "DTSTART;TZID=America/New_York:20270104T220000", "RRULE:FREQ=WEEKLY;BYDAY=MO,TH"))
    [made] = _send(client, body, tz=60)["added"]
    row = client.get(f"/reminders/{made}").json()
    assert row["due_at"].startswith("2027-01-05T03:00")
    done = client.post(f"/reminders/{made}/complete?tz_offset_minutes=60")
    assert done.json()["due_at"].startswith("2027-01-08T03:00"), done.text


@pytest.mark.parametrize(
    "excluded",
    [
        ("EXDATE:20301014T130000Z",),
        ("EXDATE;TZID=Europe/London:20301014T140000",),
        ("EXDATE;VALUE=DATE:20301014",),
        ("EXDATE:20301007T130000Z,20301014T130000Z",),
        ("EXDATE:20301007T130000Z", "EXDATE:20301014T130000Z"),
    ],
)
def test_a_cancelled_date_is_not_the_next_time(excluded):
    reading = _read("DTSTART:20300930T130000Z", "RRULE:FREQ=WEEKLY", *excluded)
    [event] = reading.events
    assert (event.due_at, event.excepted) == (datetime(2030, 10, 21, 13), False)


def test_a_later_cancelled_date_is_said(client):
    body = _file(("SUMMARY:Class", "DTSTART:20990105T130000Z", "RRULE:FREQ=WEEKLY", "EXDATE:20990112T130000Z"))
    sent = _send(client, body)
    assert [row["text"] for row in sent["excepted"]] == ["Class"]


@pytest.mark.parametrize("cancelled", [(), ("STATUS:CANCELLED",)])
def test_a_moved_occurrence_does_not_ring_at_its_old_time(client, cancelled):
    master = ("UID:abc", "SUMMARY:Class", "DTSTART:20990105T130000Z", "RRULE:FREQ=WEEKLY")
    moved = ("UID:abc", "SUMMARY:Class", "RECURRENCE-ID:20990105T130000Z", "DTSTART:20990106T150000Z", *cancelled)
    sent = _send(client, _file(moved, master))
    due = sorted(client.get(f"/reminders/{row}").json()["due_at"][:16] for row in sent["added"])
    assert due == (["2099-01-12T13:00"] if cancelled else ["2099-01-06T15:00", "2099-01-12T13:00"])


def test_a_series_with_every_date_cancelled_is_not_brought_in():
    reading = _read("DTSTART:20301015T130000Z", "RRULE:FREQ=WEEKLY;COUNT=2", "EXDATE:20301015T130000Z,20301022T130000Z")
    assert not reading.events and "cancelled" in reading.skipped[0]["reason"]


@pytest.mark.parametrize(
    ("rule", "start", "found"),
    [
        ("monthly", (1, 1, 31), (2030, 10, 31)),
        ("FREQ=MONTHLY;INTERVAL=5", (1990, 1, 31), (2030, 11, 30)),
        ("FREQ=YEARLY", (1996, 2, 29), (2031, 2, 28)),
        ("FREQ=YEARLY;INTERVAL=4", (1996, 2, 29), (2032, 2, 29)),
        ("FREQ=MONTHLY;BYDAY=2TU", (1, 1, 9), (2030, 11, 12)),
    ],
)
def test_an_old_monthly_or_yearly_series_is_not_walked_turn_by_turn(monkeypatch, rule, start, found):
    steps = []
    real = ics_repeat.recognise_rules.next_occurrence
    monkeypatch.setattr(ics_repeat.recognise_rules, "next_occurrence", lambda *a: steps.append(1) or real(*a))
    at = ics_repeat.next_time(rule, datetime(*start, 9, tzinfo=timezone.utc), datetime(2030, 10, 10, tzinfo=timezone.utc))
    assert at == datetime(*found, 9, tzinfo=timezone.utc) and len(steps) < 4


@pytest.mark.parametrize("rule", ["FREQ=DAILY;COUNT=5000", "FREQ=WEEKLY;BYDAY=TU,TH;COUNT=5000", "FREQ=MONTHLY;COUNT=5000"])
def test_a_long_count_is_not_walked_time_by_time(monkeypatch, rule):
    real = ics_repeat.recognise_rules.next_occurrence
    at = START
    for _ in range(4999):
        at = real(ics_repeat.recognise_rules.__dict__["_STORED_REPEATS"].get(rule.split(";COUNT")[0], rule.split(";COUNT")[0]), at, START.day)
    steps = []
    monkeypatch.setattr(ics_repeat.recognise_rules, "next_occurrence", lambda *a: steps.append(1) or real(*a))
    assert ics_repeat.stored(rule, START).endswith(f"UNTIL={at:%Y%m%d}") and len(steps) < 10


def test_a_month_day_that_shifts_exactly_is_still_monthly():
    [event] = _read("DTSTART;TZID=America/New_York:20270115T220000", "RRULE:FREQ=MONTHLY;BYMONTHDAY=15", tz=60).events
    assert (event.recurring, event.once, event.due_at.day) == ("monthly", False, 16)


def test_two_utc_series_an_hour_apart_stay_two_for_a_reader_with_summer_time(client, monkeypatch):
    from zoneinfo import ZoneInfo

    from tessellate.core import config

    monkeypatch.setattr(config, "loaded_user_now", lambda: datetime.now(timezone.utc).astimezone(ZoneInfo("Europe/London")))
    offset = int(config.loaded_user_now().utcoffset().total_seconds() // 60)
    body = _file(*[("SUMMARY:Take pills", f"DTSTART:20990105T{hour}0000Z", "RRULE:FREQ=DAILY") for hour in ("08", "09")])
    assert len(_send(client, body, tz=offset)["added"]) == 2


def test_a_month_end_goes_back_to_the_31st_after_a_short_month():
    now = datetime(2031, 2, 10, tzinfo=timezone.utc)
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Rent", "DTSTART:20301231T093000Z", "RRULE:FREQ=MONTHLY", "END:VEVENT", "END:VCALENDAR", ""])
    [event] = ics_import.read(body, 0, now=now).events
    assert (event.due_at, event.repeat_day) == (datetime(2031, 2, 28, 9, 30), 31)


@pytest.mark.parametrize(
    ("rows", "said"),
    [
        ([], ""),
        ([{"text": "Rent day", "reason": "line 9: already past"}], " Skipped 1: “Rent day” (already past)."),
        ([{"text": "", "reason": "line 3: no title"}, {"text": "Gym", "reason": "line 9: already here"}], " Skipped 2: line 3: no title and more."),
    ],
)
def test_an_event_left_out_is_named_not_its_line(rows, said):
    """"Skipped 1: line 9: already past" sent the reader to the file to learn which event it was."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = (Path(__file__).resolve().parents[1] / "frontend/js/reminder-edit.js").read_text(encoding="utf-8")
    start = source.index("  function skippedEvents(")
    script = source[start : source.index("\n  }\n", start) + 5] + f"\nprocess.stdout.write(skippedEvents({json.dumps(rows)}));"
    assert subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True).stdout == said
