"""A series from a zone whose clocks change on other days than the person's repeats on that zone's clock
(L-general-8504). It came in once. Fixed dates: the US changes on 14 March and 7 November 2027, the UK on
28 March and 31 October, Australia on 4 April and 3 October."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest

from tessellate.ai import due_summary
from tessellate.core import ics_import, ics_zones
from tessellate.repo import reminders as reminder_repo

from tests._clock import SUITE_NOW, pin_clock

NOW = SUITE_NOW.replace(tzinfo=None)  # Saturday 1 August 2026, noon UTC
LONDON, NEW_YORK, SYDNEY = (ZoneInfo(z) for z in ("Europe/London", "America/New_York", "Australia/Sydney"))


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _cal(*events) -> str:
    out = ["BEGIN:VCALENDAR"]
    for lines in events:
        out += ["BEGIN:VEVENT", *lines, "END:VEVENT"]
    return "\r\n".join([*out, "END:VCALENDAR"])


def _read(*lines, mine=LONDON, offset=60):
    reading = ics_import.read(_cal(["SUMMARY:Thing", *lines]), offset, mine, now=NOW)
    assert len(reading.events) == 1, reading.skipped
    return reading.events[0]


def _on(moment: datetime, zone) -> datetime:
    return moment.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)


def _rings(event, mine, count: int = 70) -> list[datetime]:
    """The moments the kept reminder rings at (naive UTC), stepped the way the store steps it."""
    zone = ics_zones.series_zone(event.repeat_zone, mine)
    out = [event.due_at]
    while len(out) < count:
        out.append(reminder_repo.next_due(event.recurring, event.due_at, out[-1], zone, event.repeat_day))
    return out


@pytest.mark.parametrize("mine", [LONDON, SYDNEY])
def test_a_us_series_keeps_its_own_clock_across_both_changes_of_both_zones(mine):
    event = _read("DTSTART;TZID=America/New_York:20260804T100000", "RRULE:FREQ=WEEKLY", mine=mine)
    assert event.recurring == "weekly" and not event.once and event.repeat_zone == "America/New_York"
    rings = _rings(event, mine)
    assert rings[-1] > datetime(2027, 11, 10)
    assert {_on(at, NEW_YORK).strftime("%a %H:%M") for at in rings} == {"Tue 10:00"}
    assert len({_on(at, mine).strftime("%H:%M") for at in rings}) > 1  # the person's clock does move


def test_a_day_a_zone_puts_on_the_persons_tomorrow_stays_that_zones_day():
    #: Tuesday 22:00 in New York is Wednesday in Sydney, whichever side of the changes.
    event = _read("DTSTART;TZID=America/New_York:20260804T220000", "RRULE:FREQ=WEEKLY;BYDAY=TU", mine=SYDNEY)
    assert event.repeat_zone == "America/New_York" and event.recurring == "weekly"
    assert {_on(at, NEW_YORK).strftime("%a %H:%M") for at in _rings(event, SYDNEY)} == {"Tue 22:00"}


#: A yearly 27 March is inside the weeks the two zones disagree only in the years the UK changes after it.
@pytest.mark.parametrize("rule, start", [("FREQ=DAILY", "20260811"), ("FREQ=MONTHLY;BYDAY=2TU", "20260811"),
                                         ("FREQ=MONTHLY", "20260811"), ("FREQ=YEARLY", "20270327")])
def test_other_shapes_keep_the_zone_too(rule, start):
    event = _read(f"DTSTART;TZID=America/New_York:{start}T100000", f"RRULE:{rule}")
    assert not event.once and event.repeat_zone == "America/New_York"
    assert {_on(at, NEW_YORK).strftime("%H:%M") for at in _rings(event, LONDON, 30)} == {"10:00"}


def test_a_utc_series_stays_on_utc():
    event = _read("DTSTART:20260803T090000Z", "RRULE:FREQ=WEEKLY")
    assert event.recurring == "weekly" and event.repeat_zone == "UTC"
    assert {at.strftime("%H:%M") for at in _rings(event, LONDON)} == {"09:00"}


def test_a_series_the_persons_clock_holds_names_no_zone():
    for zone in ("Europe/London", "Europe/Paris"):  # Paris changes when London does
        event = _read(f"DTSTART;TZID={zone}:20260803T090000", "RRULE:FREQ=WEEKLY")
        assert event.recurring == "weekly" and event.repeat_zone is None, zone


def test_a_zone_the_file_describes_itself_is_kept_by_its_rules():
    zone = ["BEGIN:VTIMEZONE", "TZID:Office", "BEGIN:DAYLIGHT", "DTSTART:19700308T020000", "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU",
            "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "END:DAYLIGHT", "BEGIN:STANDARD", "DTSTART:19701101T020000",
            "RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU", "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "END:STANDARD", "END:VTIMEZONE"]
    body = "\r\n".join(["BEGIN:VCALENDAR", *zone, "BEGIN:VEVENT", "SUMMARY:Thing", "DTSTART;TZID=Office:20260804T100000",
                        "RRULE:FREQ=WEEKLY", "END:VEVENT", "END:VCALENDAR"])
    event, = ics_import.read(body, 60, LONDON, now=NOW).events
    assert event.recurring == "weekly" and ics_zones.zone_named(event.repeat_zone) is not None
    assert len(event.repeat_zone) <= 120
    assert {_on(at, NEW_YORK).strftime("%a %H:%M") for at in _rings(event, LONDON)} == {"Tue 10:00"}


def test_a_fixed_offset_series_is_kept_on_it():
    event = _read("DTSTART;TZID=GMT+05:30:20260804T100000", "RRULE:FREQ=WEEKLY")
    assert event.recurring == "weekly" and ics_zones.zone_named(event.repeat_zone).utcoffset(None) == timedelta(hours=5, minutes=30)


def test_an_excluded_day_is_the_zones_day():
    #: 22:00 on Tuesday 30 March in New York is already Wednesday in London; that one does not ring.
    event = _read("DTSTART;TZID=America/New_York:20260804T220000", "RRULE:FREQ=WEEKLY", "EXDATE;TZID=America/New_York:20270330T220000")
    assert event.repeat_zone == "America/New_York" and event.skips == '["2027-03-30"]'
    zone = ics_zones.series_zone(event.repeat_zone, LONDON)
    after = datetime(2027, 3, 24, 12)
    skips = {datetime(2027, 3, 30).date(): ""}
    assert reminder_repo.next_due(event.recurring, event.due_at, after, zone, None, skips) == datetime(2027, 4, 7, 2)


# --- in the store -------------------------------------------------------------


@pytest.fixture
def book(client):
    client.put("/preferences", json={"timezone": "Europe/London"})
    return client


SERIES = ["UID:s@x", "SUMMARY:Standup", "DTSTART;TZID=America/New_York:20270309T100000", "RRULE:FREQ=WEEKLY"]


def _up(client, body: str) -> dict:
    answer = client.post("/reminders/import.ics", files={"file": ("c.ics", body.encode(), "text/calendar")}, data={"tz_offset_minutes": "60"})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _only(client) -> dict:
    row, = client.get("/reminders").json()
    return row


def _tick(client, row_id: int) -> str:
    return client.post(f"/reminders/{row_id}/complete?tz_offset_minutes=60").json()["due_at"][:16]


#: 10:00 in New York either side of 14 and 28 March, then of 31 October and 7 November 2027, as UTC.
SPRING = ["2027-03-09T15:00", "2027-03-16T14:00", "2027-03-23T14:00", "2027-03-30T14:00"]


def test_done_rolls_it_on_at_the_zones_time(book):
    assert not _up(book, _cal(SERIES))["once"]
    row = _only(book)
    assert row["repeat_zone"] == "America/New_York" and row["repeat_words"] == "weekly, New York time"
    assert [row["due_at"][:16], *[_tick(book, row["id"]) for _ in range(3)]] == SPRING
    later = [_tick(book, row["id"]) for _ in range(32)]
    assert later[-3:] == ["2027-10-26T14:00", "2027-11-02T14:00", "2027-11-09T15:00"]


def test_the_same_file_again_adds_nothing_and_a_rolled_one_is_still_known(book):
    _up(book, _cal(SERIES))
    _tick(book, _only(book)["id"])
    report = _up(book, _cal(SERIES))
    assert not report["added"], report
    _only(book)


def test_the_export_says_the_zone_and_reads_back_the_same(book):
    _up(book, _cal(SERIES))
    row = _only(book)
    out = book.get("/reminders/export.ics").text.replace("\r\n ", "")
    assert "DTSTART;TZID=America/New_York:20270309T100000" in out and "TZID:America/New_York" in out
    assert "X-TESSELLATE-ZONE:America/New_York" in out
    _up(book, out)
    again = _only(book)
    assert (again["repeat_zone"], again["recurring"], again["due_at"]) == ("America/New_York", "weekly", row["due_at"])
    link = book.get(f"/reminders/{row['id']}/calendar-links").json()["google"]
    assert "ctz=America%2FNew_York" in link and "20270309T100000" in link


def test_it_comes_back_on_an_empty_notebook_with_its_zone(book):
    _up(book, _cal(SERIES))
    out = book.get("/reminders/export.ics").text
    book.delete(f"/reminders/{_only(book)['id']}")
    _up(book, out)
    assert _only(book)["repeat_zone"] == "America/New_York"


def test_the_persons_own_new_repeat_is_on_their_clock_and_a_new_time_keeps_the_zone(book):
    _up(book, _cal(SERIES))
    row = _only(book)
    moved = book.put(f"/reminders/{row['id']}?tz_offset_minutes=60", json={"due_at": "2027-03-09T16:00:00Z"}).json()
    assert moved["repeat_zone"] == "America/New_York"
    assert _tick(book, row["id"]) == "2027-03-16T15:00"  # 11:00 in New York, summer time there
    changed = book.put(f"/reminders/{row['id']}?tz_offset_minutes=60", json={"recurring": "daily"}).json()
    assert changed["repeat_zone"] is None and changed["repeat_words"] == "daily"


def test_a_copy_keeps_the_zone_and_a_zone_no_one_knows_is_refused(book):
    body = {"text": "Copy", "due_at": "2027-03-09T15:00:00Z", "recurring": "weekly", "repeat_zone": "America/New_York"}
    assert book.post("/reminders", json=body).json()["repeat_zone"] == "America/New_York"
    assert book.post("/reminders", json=body | {"repeat_zone": "Mars/Olympus"}).status_code == 422
    assert book.post("/reminders", json=body | {"recurring": "none"}).json()["repeat_zone"] is None


def test_the_timeline_draws_the_coming_times_at_the_zones_time(book):
    _up(book, _cal(SERIES))
    rows = book.get("/timeline?scale=day&kinds=reminder&start=2027-03-08T00:00:00Z&end=2027-04-02T00:00:00Z&tz=60&also=true").json()
    said = str(rows)
    for moment in ("2027-03-16T14:00", "2027-03-23T14:00", "2027-03-30T14:00"):
        assert moment in said, moment


def test_the_chat_lists_them_at_the_persons_time(book):
    #: Monday 29 March in London is after the UK change: 10:00 in New York is 15:00 there, and 14:00 the week before.
    _up(book, _cal(SERIES))
    from tessellate.api import chat_loaders
    from tessellate.core import deps

    with deps.get_db().session() as session:
        row, = chat_loaders._reminders(session)
    now = datetime(2027, 3, 1, 9)
    for day, hour in ((datetime(2027, 3, 23), 14), (datetime(2027, 3, 30), 15)):
        at = [at for at, _, _ in due_summary.times(row, day.date(), day.date(), now) if at.date() == day.date()]
        assert at == [day.replace(hour=hour)]


def test_a_sync_line_carries_the_zone(book):
    from tessellate.core import deps
    from tessellate.entry import sync_reminders

    _up(book, _cal(SERIES))
    with deps.get_db().session() as session:
        row = reminder_repo.every(session)[0]
        line = sync_reminders.Reminders().record(row)
        assert line["repeat_zone"] == "America/New_York"
        assert sync_reminders.Reminders().values(line)["repeat_zone"] == "America/New_York"
        assert sync_reminders.Reminders().values(line | {"repeat_zone": "Mars/Olympus"})["repeat_zone"] is None


@pytest.mark.parametrize("zone", ["Custom-3.2.6.2.0.-240_11.1.6.2.0.-300", "UTC+0530"])
def test_a_zone_with_no_iana_name_exports_and_reads_back(book, zone):
    body = {"text": "Call", "due_at": "2027-03-09T15:00:00Z", "recurring": "weekly", "repeat_zone": zone}
    assert book.post("/reminders", json=body).status_code == 201
    out = book.get("/reminders/export.ics").text.replace("\r\n ", "")
    assert f"DTSTART;TZID={zone}:" in out and f"TZID:{zone}" in out and "TZNAME:None" not in out
    book.delete(f"/reminders/{_only(book)['id']}")
    _up(book, out)
    again = _only(book)
    assert (again["repeat_zone"], again["recurring"]) == (zone, "weekly")
    assert again["due_at"].startswith("2027-03-09T15:00")


#: Google takes a named zone only, so a kept zone with no name is sent as the named zone that rings at the same moments.
@pytest.mark.parametrize("zone, wall", [("Custom-3.2.6.2.0.-240_11.1.6.2.0.-300", "20270309T100000"),
                                        ("UTC+0530", "20270309T203000"), ("UTC+0545", "20270309T204500")])
def test_the_google_link_repeats_a_zone_with_no_name_of_its_own(book, zone, wall):
    made = book.post("/reminders", json={"text": "Call", "due_at": "2027-03-09T15:00:00Z", "recurring": "weekly", "repeat_zone": zone}).json()
    assert not made["google_once"]
    link = parse_qs(urlsplit(book.get(f"/reminders/{made['id']}/calendar-links").json()["google"]).query)
    assert link["recur"] == ["RRULE:FREQ=WEEKLY"] and link["dates"][0].startswith(wall)
    named = ZoneInfo(link["ctz"][0])
    kept = ics_zones.zone_named(zone)
    days = [datetime(2027, 3, 9, 10) + timedelta(days=n) for n in range(0, 3000, 1)]
    assert all(day.replace(tzinfo=named).utcoffset() == day.replace(tzinfo=kept).utcoffset() for day in days)


def test_a_zone_like_no_other_says_google_gets_it_once(book):
    made = book.post("/reminders", json={"text": "Odd", "due_at": "2027-03-09T15:00:00Z", "recurring": "weekly", "repeat_zone": "UTC+0217"}).json()
    assert made["google_once"]
    link = book.get(f"/reminders/{made['id']}/calendar-links").json()["google"]
    assert "recur=" not in link and "20270309T150000Z" in link
    named = book.post("/reminders", json={"text": "Even", "due_at": "2027-03-09T15:00:00Z", "recurring": "weekly"}).json()
    assert not named["google_once"]
