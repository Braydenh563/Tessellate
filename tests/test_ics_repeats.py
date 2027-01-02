"""A calendar's repeating events come in repeating, however the calendar spells the repeat.

Found by importing a file as Google writes one: a weekly class with an end came in as a single reminder with
nothing said, and a class begun two years ago was dropped as "already past"."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from tessellate.ai import recognise_rules
from tessellate.core import ics_import
from tessellate.core.database import Reminder

from tests._clock import SUITE_NOW, cpu_now, pin_clock

NOW = datetime(2030, 10, 9, 0, 0, tzinfo=timezone.utc)  # a Wednesday
START = datetime(2030, 10, 8, 9, 30, tzinfo=timezone.utc)  # a Tuesday


@pytest.mark.parametrize(
    ("rule", "kept"),
    [
        ("FREQ=WEEKLY;BYDAY=TU", "weekly"),
        ("FREQ=WEEKLY;WKST=MO;UNTIL=20301231T125959Z;BYDAY=TU,TH", "FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20301231"),
        ("FREQ=WEEKLY;COUNT=3;INTERVAL=1;BYDAY=TU;WKST=SU", "FREQ=WEEKLY;BYDAY=TU;UNTIL=20301022"),
        ("FREQ=WEEKLY;COUNT=1", "FREQ=WEEKLY;UNTIL=20301008"),
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;WKST=SU", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"),
        ("FREQ=YEARLY;BYMONTHDAY=8;BYMONTH=10", "FREQ=YEARLY;BYMONTHDAY=8"),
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
    #: A start on the rule's own day: DTSTART is a time of the series whether the rule names its day or not.
    day = {"FREQ=MONTHLY;BYDAY=FR;BYSETPOS=-1": "20301025", "FREQ=MONTHLY;BYMONTHDAY=-1": "20301031"}.get(rule, "20301008")
    assert _kept(rule, f"DTSTART:{day}T093000Z") == kept


def _kept(rule: str, start: str = "DTSTART:20301008T093000Z", tz: int = 0) -> str | None:
    """The `recurring` a file with this rule comes in with, or None when a reminder cannot say it."""
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Yoga", start, f"RRULE:{rule}", "END:VEVENT", "END:VCALENDAR", ""])
    events = ics_import.read(body, tz, now=datetime(2030, 10, 7)).events
    return None if not events or events[0].once else events[0].recurring


def _read(*lines: str, tz: int = 0) -> ics_import.IcsReading:
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Yoga", *lines, "END:VEVENT", "END:VCALENDAR", ""])
    return ics_import.read(body, tz, now=NOW.replace(tzinfo=None))


def test_a_series_begun_long_ago_comes_in_at_its_next_time_on_its_own_clock():
    """09:30 in Sydney is 23:30 UTC in June and 22:30 in October: the clock kept is the event's."""
    lines = ["DTSTART;TZID=Australia/Sydney:20280606T093000", "DTEND;TZID=Australia/Sydney:20280606T103000", "RRULE:FREQ=WEEKLY;BYDAY=TU"]
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Yoga", *lines, "END:VEVENT", "END:VCALENDAR", ""])
    #: Kept only for a reader whose clocks change with the event's: any other would ring an hour out for half the year.
    [event] = ics_import.read(body, 600, ZoneInfo("Australia/Sydney"), now=NOW.replace(tzinfo=None)).events
    assert (event.due_at, event.recurring) == (datetime(2030, 10, 14, 22, 30), "weekly")
    assert event.end_at == datetime(2030, 10, 14, 23, 30)


def test_the_repeat_may_come_before_the_start():
    [event] = _read("RRULE:FREQ=WEEKLY;COUNT=2", "DTSTART:20301015T093000Z").events
    assert event.recurring == "FREQ=WEEKLY;UNTIL=20301022"


def test_an_ended_series_is_left_out_and_said():
    reading = _read("DTSTART:20280606T093000Z", "RRULE:FREQ=WEEKLY;COUNT=3")
    assert not reading.events and "already over" in reading.skipped[0]["reason"]


def test_a_repeat_that_cannot_be_kept_is_said(client):
    [event] = _read("DTSTART:20301015T093000Z", "RRULE:FREQ=HOURLY").events
    assert (event.recurring, event.once) == ("none", True)
    sent = _import(client, ("Ahead", "20991015T093000Z", "FREQ=HOURLY"), ("Gone", "20201015T093000Z", "FREQ=HOURLY;COUNT=3"))
    assert [row["text"] for row in sent["once"]] == ["Ahead"], "one that did not come in is not said to be in"
    assert [(row["text"], "repeat" in row["reason"]) for row in sent["skipped"]] == [("Gone", True)]


def test_a_very_old_daily_series_is_not_walked_day_by_day():
    began = cpu_now()
    [event] = _read("DTSTART:19900101T090000Z", "RRULE:FREQ=DAILY").events
    assert (event.due_at, event.recurring) == (datetime(2030, 10, 9, 9), "daily") and cpu_now() - began < 2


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


@pytest.mark.parametrize("zone", [";TZID=Europe/London", ""])
def test_the_same_file_after_the_clocks_change_adds_nothing(client, monkeypatch, zone):
    """A London series, and one with no zone, read in July and again in December, then once the reminder has rolled on."""
    from tessellate.core import config

    clock = [datetime(2030, 7, 1, tzinfo=timezone.utc)]
    pin_clock(monkeypatch, lambda: clock[0])
    monkeypatch.setattr(config, "loaded_user_now", lambda: clock[0].astimezone(ZoneInfo("Europe/London")))
    stamp = "20300107T090000"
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
    assert _kept("FREQ=DAILY;INTERVAL=0") is None
    assert _kept("FREQ=DAILY;UNTIL=99991231T235959Z", "DTSTART:20301008T093000", tz=600) in ("daily", "FREQ=DAILY;UNTIL=99991231")


@pytest.mark.parametrize(
    ("rule", "kept"),
    [
        ("FREQ=WEEKLY;BYDAY=MO,TH", "FREQ=WEEKLY;BYDAY=TU,FR"),
        ("FREQ=WEEKLY;BYDAY=MO,TH;UNTIL=20320301T045959Z", "FREQ=WEEKLY;BYDAY=TU,FR;UNTIL=20320301"),
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TH", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,FR"),
    ],
)
def test_weekdays_are_kept_as_the_readers_days(rule, kept):
    [event] = _read("DTSTART;TZID=America/Bogota:20270104T220000", f"RRULE:{rule}", tz=60).events
    assert (event.recurring, event.once) == (kept, False)


@pytest.mark.parametrize(("start", "rule"), [("20270111T220000", "FREQ=MONTHLY;BYDAY=2MO"),
                                             ("20270104T220000", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,SU")])
def test_a_day_that_cannot_be_shifted_is_counted_on_the_events_own_clock(start, rule):
    """The person's days cannot say it, so it is not moved: the repeat keeps New York's (L-general-8504)."""
    [event] = _read(f"DTSTART;TZID=America/New_York:{start}", f"RRULE:{rule}", tz=60).events
    assert (event.once, event.repeat_zone) == (False, "America/New_York")
    assert event.due_at > datetime(2030, 10, 8)


@pytest.mark.parametrize(("start", "rule"), [("20270129T220000", "FREQ=MONTHLY;BYMONTHDAY=29"), ("20270131T220000", "FREQ=MONTHLY")])
def test_a_month_day_shorter_months_skip_is_one_time_at_the_next(start, rule):
    """No clock holds it: the calendar skips the months without that day, and a reminder takes their last."""
    [event] = _read(f"DTSTART;TZID=America/New_York:{start}", f"RRULE:{rule}", tz=60).events
    assert (event.recurring, event.once, event.repeat_zone) == ("none", True, None)
    assert event.due_at > datetime(2030, 10, 8)


def test_a_utc_series_has_its_weekdays_in_utc():
    [event] = _read("DTSTART:20270104T230000Z", "RRULE:FREQ=WEEKLY;BYDAY=MO,TH", tz=600).events
    assert event.recurring == "FREQ=WEEKLY;BYDAY=TU,FR"


def test_done_rolls_a_shifted_series_to_the_right_day(client, monkeypatch):
    pin_clock(monkeypatch, datetime(2027, 1, 1, tzinfo=timezone.utc))
    body = _file(("SUMMARY:Call", "DTSTART;TZID=America/Bogota:20270104T220000", "RRULE:FREQ=WEEKLY;BYDAY=MO,TH"))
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
    assert (event.due_at, event.recurring) == (datetime(2030, 10, 21, 13), "weekly")


def test_a_later_cancelled_date_stays_left_out(client, session):
    body = _file(("SUMMARY:Class", "DTSTART:20990105T130000Z", "RRULE:FREQ=WEEKLY", "EXDATE:20990112T130000Z"))
    sent = _send(client, body)
    assert session.get(Reminder, sent["added"][0]).skip_dates == '["2099-01-12"]'


@pytest.mark.parametrize("cancelled", [(), ("STATUS:CANCELLED",)])
def test_a_moved_occurrence_does_not_ring_at_its_old_time(client, cancelled):
    master = ("UID:abc", "SUMMARY:Class", "DTSTART:20990105T130000Z", "RRULE:FREQ=WEEKLY")
    moved = ("UID:abc", "SUMMARY:Class", "RECURRENCE-ID:20990105T130000Z", "DTSTART:20990106T150000Z", *cancelled)
    sent = _send(client, _file(moved, master))
    due = sorted(client.get(f"/reminders/{row}").json()["due_at"][:16] for row in sent["added"])
    assert due == (["2099-01-12T13:00"] if cancelled else ["2099-01-06T15:00", "2099-01-12T13:00"])


def test_a_series_with_every_date_cancelled_is_not_brought_in():
    reading = _read("DTSTART:20301015T130000Z", "RRULE:FREQ=WEEKLY;COUNT=2", "EXDATE:20301015T130000Z,20301022T130000Z")
    assert not reading.events and "over" in reading.skipped[0]["reason"]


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
def test_an_old_monthly_or_yearly_series_is_not_walked_turn_by_turn(rule, start, found):
    """The file starts it on a day it names; the reminder stands on its next time."""
    stored = {"monthly": "FREQ=MONTHLY"}.get(rule, rule)
    if stored.startswith("FREQ=MONTHLY") and start[2] == 31:
        stored += ";BYMONTHDAY=-1"
    if stored == "FREQ=YEARLY" and start[1:] == (2, 29):
        stored += ";BYMONTH=2;BYMONTHDAY=-1"
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Old", f"DTSTART:{max(start[0], 1900)}{start[1]:02}{start[2]:02}T090000Z", f"RRULE:{stored}", "END:VEVENT", "END:VCALENDAR"])
    began = cpu_now()
    [event] = ics_import.read(body, 0, now=datetime(2030, 10, 10)).events
    assert event.due_at == datetime(*found, 9) and not event.once and cpu_now() - began < 3


@pytest.mark.parametrize("rule", ["FREQ=DAILY;COUNT=5000", "FREQ=WEEKLY;BYDAY=TU,TH;COUNT=5000", "FREQ=MONTHLY;COUNT=5000"])
def test_a_long_count_is_not_walked_time_by_time(rule):
    at, plain = START, rule.split(";COUNT")[0]
    for _ in range(4999):
        at = recognise_rules.next_occurrence(recognise_rules._STORED_REPEATS.get(plain, plain), at, START.day)
    began = cpu_now()
    kept = _kept(rule)
    assert kept.endswith(f"UNTIL={at:%Y%m%d}") and cpu_now() - began < 3


def test_a_month_day_that_shifts_exactly_is_still_monthly():
    [event] = _read("DTSTART;TZID=America/Bogota:20270115T220000", "RRULE:FREQ=MONTHLY;BYMONTHDAY=15", tz=60).events
    assert (event.recurring, event.once, event.due_at.day) == ("monthly", False, 16)


def test_two_utc_series_an_hour_apart_stay_two_for_a_reader_with_summer_time(client, monkeypatch):
    from tessellate.core import config

    pin_clock(monkeypatch, SUITE_NOW)
    monkeypatch.setattr(config, "loaded_user_now", lambda: SUITE_NOW.astimezone(ZoneInfo("Europe/London")))
    offset = int(config.loaded_user_now().utcoffset().total_seconds() // 60)
    body = _file(*[("SUMMARY:Take pills", f"DTSTART:20990105T{hour}0000Z", "RRULE:FREQ=DAILY") for hour in ("08", "09")])
    assert len(_send(client, body, tz=offset)["added"]) == 2


def test_a_month_end_goes_back_to_the_31st_after_a_short_month():
    now = datetime(2031, 2, 10)
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", "SUMMARY:Rent", "DTSTART:20301231T093000Z", "RRULE:FREQ=MONTHLY;BYMONTHDAY=-1", "END:VEVENT", "END:VCALENDAR", ""])
    [event] = ics_import.read(body, 0, now=now).events
    assert (event.due_at, event.repeat_day) == (datetime(2031, 2, 28, 9, 30), 31)
