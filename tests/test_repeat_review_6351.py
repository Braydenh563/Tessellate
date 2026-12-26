"""L-general-6351, the review: the weekday stays the rule's, "for N times" counts days that happen, an empty year is
asked, and the calendar file repeats on the person's own days (local time with its time zone), not on UTC's."""

from datetime import datetime, timezone
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
from dateutil import rrule, tz

from tessellate.ai import recognise_reminders as reminders
from tessellate.ai import recognise_windows

NOW = datetime(2026, 12, 26, 8, 0)  # a Saturday


@pytest.fixture(autouse=True)
def _australia(monkeypatch):
    monkeypatch.setitem(recognise_windows._HEMISPHERE, "reported", "en-AU")  # noqa: SLF001


def _turns(read, count):
    at, out = read["due_at"], []
    for _ in range(count):
        out.append(at.date().isoformat())
        at = reminders.next_occurrence(read["recurring"], at, at.day)
    return out


@pytest.mark.parametrize("said, turns", [
    # 1 January is a holiday: the next Friday, never the Saturday.
    ("every friday except bank holidays for 4 weeks", ["2027-01-08", "2027-01-15"]),
    ("every friday except bank holidays at 9am", ["2027-01-08", "2027-01-15"]),
    ("pay rent monthly on the 1st except bank holidays", ["2027-02-01", "2027-03-01"]),
])
def test_the_weekday_belongs_to_the_rule(said, turns):
    read = reminders.parse_reminder_text(said, NOW)
    assert not read.get("ask"), read
    assert _turns(read, len(turns)) == turns, read["recurring"]


@pytest.mark.parametrize("said", [
    "every day except in december for 6 times at 9am",
    "water plants every day for 6 times except in december at 9am",
])
def test_for_n_times_counts_the_days_that_happen(said):
    read = reminders.parse_reminder_text(said, NOW)
    assert not read.get("ask"), read
    at, turns = read["due_at"], []
    while not reminders.past_end(read["recurring"], at.date()):
        turns.append(at.date().isoformat())
        at = reminders.next_occurrence(read["recurring"], at)
    assert turns == [f"2027-01-0{n}" for n in range(1, 7)], read["recurring"]


def test_every_month_left_out_is_asked():
    months = "january, february, march, april, may, june, july, august, september, october, november and december"
    read = reminders.parse_reminder_text(f"gym every day except in {months}", NOW)
    assert read["ask"] and read["due_at"] is None and read.get("recurring", "none") == "none", read


def _calendar_turns(text, count):
    """What a calendar works out from the file, with its own VTIMEZONE and no zone database."""
    lines = text.replace("\r\n ", "").split("\r\n")
    start = next(i for i, line in enumerate(lines) if line == "BEGIN:VEVENT")
    zones = tz.tzical(StringIO("\n".join(line for line in lines[:start] if line) + "\nEND:VCALENDAR\n"))
    event = lines[start:lines.index("END:VEVENT")]

    def moment(params, value):
        if value.endswith("Z"):
            return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=zones.get(params.split("TZID=")[1]))

    out = rrule.rruleset()
    first = None
    for line in event:
        head, _, value = line.partition(":")
        name, _, params = head.partition(";")
        if name == "DTSTART":
            first = moment(params, value)
        elif name in ("EXDATE", "RDATE"):
            for one in value.split(","):
                (out.exdate if name == "EXDATE" else out.rdate)(moment(params, one))
        elif name == "RRULE":
            out.rrule(rrule.rrulestr(value, dtstart=first))
    return [at for at, _ in zip(out, range(count))]


@pytest.mark.parametrize("zone", ["Australia/Hobart", "UTC", "America/Los_Angeles"])
@pytest.mark.parametrize("rule", [
    "FREQ=WEEKLY;BYDAY=MO;HOLIDAYS=AU",
    "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1",
    "weekly",
])
def test_the_file_repeats_on_the_persons_days_across_a_clock_change(client, monkeypatch, zone, rule):
    from tessellate.core import deps

    deps.get_config().set_preference("timezone", zone)
    here = ZoneInfo(zone)
    due = datetime(2027, 3, 31 if "BYSETPOS" in rule else 29, 9, 0, tzinfo=here)
    made = client.post("/reminders", json={"text": "Standup", "due_at": due.isoformat(), "recurring": rule})
    assert made.status_code in (200, 201), made.text
    text = client.get(f"/reminders/{made.json()['id']}/export.ics").text

    expected, at = [], due
    for _ in range(12):
        expected.append(at)
        at = reminders.next_occurrence(rule, at, due.day)
    got = _calendar_turns(text, 12)
    assert [x.astimezone(here) for x in got] == expected
    assert [x.astimezone(timezone.utc) for x in got] == [x.astimezone(timezone.utc) for x in expected]


def test_the_google_link_says_the_persons_days_and_zone(client):
    from tessellate.core import deps

    deps.get_config().set_preference("timezone", "Australia/Hobart")
    made = client.post("/reminders", json={"text": "Gym", "due_at": "2027-03-29T09:00:00+11:00", "recurring": "FREQ=WEEKLY;BYDAY=MO;UNTIL=20270430"})
    link = client.get(f"/reminders/{made.json()['id']}/calendar-links").json()["google"]
    assert "ctz=Australia%2FHobart" in link and "dates=20270329T090000%2F20270329T091500" in link
    assert "UNTIL%3D20270430T135959Z" in link, link
