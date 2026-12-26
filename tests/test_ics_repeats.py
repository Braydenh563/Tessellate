"""A calendar's repeating events come in repeating, however the calendar spells the repeat.

Found by importing a file as Google writes one: a weekly class with an end came in as a single reminder with
nothing said, and a class begun two years ago was dropped as "already past"."""

from __future__ import annotations

from datetime import datetime, timezone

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
