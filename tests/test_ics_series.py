"""Another calendar's repeats, exceptions and zones: never a wrong day or time (L-general-8511).

A series is walked in the zone the file names, by `dateutil`, and kept as a
repeat only where a reminder's own stepping gives the same moments. Where it
cannot, it comes in once, at its next real time, and the report names it.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from dateutil import rrule as du

from tessellate.core import ics_import, ics_zones
from tessellate.repo import reminders as reminder_repo
from tests._clock import SUITE_NOW, cpu_now, pin_clock

NOW = SUITE_NOW.replace(tzinfo=None)  # Saturday 1 August 2026, noon UTC
LONDON, NEW_YORK, SYDNEY, AUCKLAND, SANTIAGO = (ZoneInfo(z) for z in ("Europe/London", "America/New_York", "Australia/Sydney", "Pacific/Auckland", "America/Santiago"))


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _cal(*events) -> str:
    out = ["BEGIN:VCALENDAR"]
    for lines in events:
        out += ["BEGIN:VEVENT", *lines, "END:VEVENT"]
    return "\r\n".join([*out, "END:VCALENDAR"])


def _read(*events, zone=LONDON, offset: int = 60):
    return ics_import.read(_cal(*events), offset, zone, now=NOW)


def _one(*lines, **how):
    reading = _read(["SUMMARY:Thing", *lines], **how)
    assert len(reading.events) == 1, reading.skipped
    return reading.events[0]


def _local(moment: datetime, zone=LONDON) -> datetime:
    return moment.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)


def _utc(moment: datetime, zone) -> datetime:
    return moment.replace(tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)


def _times(event, zone, count: int = 12) -> list[datetime]:
    """The moments a kept reminder rings at, stepped the way the store steps it: on the person's clock, or the
    zone it keeps."""
    zone = ics_zones.series_zone(event.repeat_zone, zone)
    out = [event.due_at]
    while len(out) < count and event.recurring != "none":
        out.append(reminder_repo.next_due(event.recurring, event.due_at, out[-1], zone, event.repeat_day))
        if out[-1] is None:
            return out[:-1]
    return out


# --- 1. exceptions ------------------------------------------------------------


def test_an_excluded_day_does_not_ring():
    event = _one("DTSTART:20260803T090000", "RRULE:FREQ=WEEKLY", "EXDATE:20260803T090000,20260810T090000")
    assert event.due_at == _utc(datetime(2026, 8, 17, 9), LONDON)
    assert event.recurring == "weekly" and not event.once


def test_a_day_excluded_later_is_kept_as_a_skip_and_the_series_goes_on():
    #: Came in once until the skips were kept with the reminder (the meeting never rang again).
    event = _one("DTSTART:20260803T090000", "RRULE:FREQ=WEEKLY", "EXDATE:20260831T090000")
    assert event.recurring == "weekly" and not event.once and event.skips == '["2026-08-31"]'


def test_a_moved_one_rings_once_at_its_new_time():
    reading = _read(
        ["UID:a@x", "SUMMARY:Choir", "DTSTART:20260803T180000", "RRULE:FREQ=WEEKLY"],
        ["UID:a@x", "SUMMARY:Choir", "RECURRENCE-ID:20260810T180000", "DTSTART:20260811T200000"],
    )
    assert not reading.skipped
    dues = sorted(e.due_at for e in reading.events)
    assert dues == [_utc(datetime(2026, 8, 3, 18), LONDON), _utc(datetime(2026, 8, 11, 20), LONDON)]
    series = next(e for e in reading.events if e.recurring == "weekly")
    assert series.due_at == _utc(datetime(2026, 8, 3, 18), LONDON) and not series.once
    assert series.skips == '["2026-08-10>20260811T190000Z"]'


def test_a_cancelled_one_is_not_added():
    reading = _read(["SUMMARY:Gone", "DTSTART:20300110T090000", "STATUS:CANCELLED"])
    assert reading.events == [] and "cancelled" in reading.skipped[0]["reason"]


def test_a_cancelled_occurrence_is_left_out_of_its_series():
    reading = _read(
        ["UID:b@x", "SUMMARY:Class", "DTSTART:20260803T180000", "RRULE:FREQ=WEEKLY"],
        ["UID:b@x", "SUMMARY:Class", "RECURRENCE-ID:20260803T180000", "DTSTART:20260803T180000", "STATUS:CANCELLED"],
    )
    assert [e.due_at for e in reading.events] == [_utc(datetime(2026, 8, 10, 18), LONDON)]


# --- 2. zones -----------------------------------------------------------------


@pytest.mark.parametrize(
    "tzid",
    ["Eastern Standard Time", '"(UTC-05:00) Eastern Time (US & Canada)"', "America/New_York", "/mozilla.org/20070129_1/America/New_York"],
)
def test_a_zone_is_read_however_it_is_written(tzid):
    assert _one(f"DTSTART;TZID={tzid}:20300110T090000").due_at == datetime(2030, 1, 10, 14, 0)


@pytest.mark.parametrize("tzid", ["Middle Earth", "Europe", '"(UTC-05:00) Somewhere: else"'])
def test_an_unknown_zone_is_said_not_guessed(tzid):
    reading = _read(["SUMMARY:Thing", f"DTSTART;TZID={tzid}:20300110T090000"])
    assert reading.events == [] and "time zone" in reading.skipped[0]["reason"]


def test_every_windows_zone_name_has_a_zone():
    missing = [name for name in ics_zones.WINDOWS if ics_zones.zone_named(name) is None]
    assert not missing


# --- 3, 4, 5. the days of a rule ----------------------------------------------


def test_every_second_week_counts_weeks_from_wkst():
    event = _one("DTSTART:20300106T090000", "RRULE:FREQ=WEEKLY;INTERVAL=2;WKST=SU;BYDAY=SU,MO;COUNT=4")
    assert event.once and event.due_at == _utc(datetime(2030, 1, 6, 9), LONDON)


@pytest.mark.parametrize(
    "start,rule,first",
    [
        ("20300201T200000", "FREQ=MONTHLY;BYMONTHDAY=1", datetime(2030, 2, 1, 20)),
        ("20300212T200000", "FREQ=MONTHLY;BYDAY=2TU", datetime(2030, 2, 12, 20)),
        ("20300212T200000", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=12", datetime(2030, 2, 12, 20)),
        ("20300131T200000", "FREQ=MONTHLY;BYMONTHDAY=-1", datetime(2030, 1, 31, 20)),
    ],
)
def test_a_rule_a_zone_moves_to_the_next_day_is_never_a_day_off(start, rule, first):
    event = _one(f"DTSTART;TZID=America/New_York:{start}", f"RRULE:{rule}")
    real = [_utc(at, NEW_YORK) for at in du.rrulestr(rule, dtstart=datetime.strptime(start, "%Y%m%dT%H%M%S"))[:24]]
    assert event.due_at == _utc(first, NEW_YORK)
    assert _times(event, LONDON) == real[: len(_times(event, LONDON))]


def test_the_day_of_the_month_is_the_day_on_the_clock_it_is_counted_by():
    """31 January at 20:00 in New York is 1 February in London: the day meant is the one on the repeat's own clock."""
    event = _one("DTSTART;TZID=America/New_York:20270131T200000", "RRULE:FREQ=MONTHLY;BYMONTHDAY=-1")
    assert event.repeat_day is None or event.repeat_day == _local(event.due_at, ics_zones.series_zone(event.repeat_zone, LONDON)).day


# --- 6, 7, 10. leaving --------------------------------------------------------


def _export(client, **body):
    client.put("/preferences", json={"timezone": "Europe/London"})
    made = client.post("/reminders", json={"text": "Meter", **body})
    assert made.status_code == 201
    return client.get("/reminders/export.ics").text


def test_a_month_end_repeat_with_an_end_exports_a_valid_until(client):
    body = _export(client, due_at="2027-01-31T09:00:00+00:00", recurring="FREQ=MONTHLY;UNTIL=20271231")
    rule = next(line for line in body.split("\r\n") if line.startswith("RRULE:"))
    assert "UNTIL=20271231T235959" in rule and "BYMONTHDAY=-1" in rule, rule


def test_a_leap_day_birthday_keeps_the_29th_through_a_round_trip(client):
    body = _export(client, due_at="2028-02-29T09:00:00+00:00", recurring="FREQ=YEARLY")
    assert "RRULE:FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=-1" in body
    held = client.get("/reminders").json()[0]
    client.delete(f"/reminders/{held['id']}")
    client.post("/reminders/import.ics", files={"file": ("c.ics", body.encode(), "text/calendar")}, data={"tz_offset_minutes": "60"})
    back = client.get("/reminders").json()[0]
    zone = LONDON
    after = reminder_repo.next_due(back["recurring"], datetime(2028, 2, 29, 9), datetime(2031, 6, 1), zone, 29)
    assert after.date() == datetime(2032, 2, 29).date() and back["recurring"] == "FREQ=YEARLY"


def test_the_google_link_keeps_a_month_end(client):
    client.put("/preferences", json={"timezone": "Europe/London"})
    made = client.post("/reminders", json={"text": "Rent", "due_at": "2027-01-31T09:00:00+00:00", "recurring": "monthly"}).json()
    link = client.get(f"/reminders/{made['id']}/calendar-links").json()["google"]
    assert "BYMONTHDAY%3D-1" in link, link


# --- 8, 9. cost and bad events ------------------------------------------------


def test_five_hundred_series_from_1900_arrive_at_their_next_time_in_seconds():
    body = [[f"SUMMARY:o{i}", "DTSTART:19000101T090000", "RRULE:FREQ=DAILY"] for i in range(500)]
    began = cpu_now()
    reading = _read(*body)
    assert cpu_now() - began < 5
    assert all(e.due_at == _utc(datetime(2026, 8, 2, 9), LONDON) and e.recurring == "daily" for e in reading.events)


def test_a_two_megabyte_file_of_awkward_series_is_read_in_seconds():
    """Each needs walking (another zone, odd rules, impossible ones): the work has a cap."""
    kinds = ["FREQ=DAILY", "FREQ=DAILY;BYMONTH=2;BYMONTHDAY=29", "FREQ=WEEKLY;COUNT=100000;BYDAY=MO,TH", "FREQ=DAILY;BYHOUR=9,17;COUNT=90000", "FREQ=MONTHLY;BYDAY=MO;BYSETPOS=6"]
    body = [[f"SUMMARY:o{i}", "DTSTART;TZID=Australia/Sydney:19000101T090000", f"RRULE:{kinds[i % 5]}"] for i in range(13000)]
    assert len(_cal(*body)) > 1_500_000
    began = cpu_now()
    _read(*body)
    assert cpu_now() - began < 25


@pytest.mark.parametrize(
    "rule",
    ["FREQ=MONTHLY;BYMONTHDAY=0;UNTIL=20400101", "FREQ=DAILY;INTERVAL=0", "FREQ=WEEKLY;INTERVAL=0;BYDAY=MO,TU", "FREQ=DAILY;BYMONTH=2;BYMONTHDAY=31",
     "FREQ=DAILY;INTERVAL=999999999", "FREQ=YEARLY;BYMONTH=13", "nonsense", "FREQ=DAILY;COUNT=x"],
)
def test_one_bad_rule_never_stops_the_others(client, rule):
    body = _cal(["SUMMARY:Bad", "DTSTART:20300101T090000", f"RRULE:{rule}"], ["SUMMARY:Good", "DTSTART:20300101T090000"])
    report = client.post("/reminders/import.ics", files={"file": ("c.ics", body.encode(), "text/calendar")}, data={"tz_offset_minutes": "0"})
    assert report.status_code == 200, report.text
    rows = {row["text"]: row for row in client.get("/reminders").json()}
    assert "Good" in rows
    assert rows.get("Bad", {}).get("recurring", "none") == "none"


@pytest.mark.parametrize("rule", ["FREQ=DAILY;INTERVAL=0", "FREQ=MONTHLY;BYMONTHDAY=0", "FREQ=MONTHLY;BYMONTHDAY=40"])
def test_a_rule_that_never_moves_on_is_not_stored(client, rule):
    answer = client.post("/reminders", json={"text": "x", "due_at": "2030-01-01T09:00:00+00:00", "recurring": rule})
    assert answer.status_code == 422, answer.text


# --- 12. counts and hours -----------------------------------------------------


def test_a_long_count_is_not_over():
    event = _one("DTSTART:20000101T090000", "RRULE:FREQ=DAILY;COUNT=100000")
    assert event.due_at == _utc(datetime(2026, 8, 2, 9), LONDON)
    assert event.recurring.startswith("FREQ=DAILY;UNTIL=2273")


def test_twice_a_day_comes_in_once_not_once_a_day():
    event = _one("DTSTART:20300101T090000", "RRULE:FREQ=DAILY;BYHOUR=9,17")
    assert event.once and event.recurring == "none" and event.due_at == _utc(datetime(2030, 1, 1, 9), LONDON)


# --- southern zones, a server with no zone, and many random rules --------------


@pytest.mark.parametrize("source", [SYDNEY, AUCKLAND, SANTIAGO])
def test_a_southern_series_in_its_own_zone_keeps_its_clock_time(source):
    event = _one(f"DTSTART;TZID={source.key}:20260105T090000", "RRULE:FREQ=WEEKLY", zone=source, offset=600)
    assert event.recurring == "weekly"
    assert {_local(at, source).strftime("%a %H:%M") for at in _times(event, source, 60)} == {"Mon 09:00"}


def test_a_southern_series_read_in_london_is_not_kept_an_hour_out():
    """Sydney's clocks move the other way: no London repeat holds it, so it keeps Sydney's (L-general-8504)."""
    event = _one("DTSTART;TZID=Australia/Sydney:20260105T090000", "RRULE:FREQ=WEEKLY")
    assert event.repeat_zone == "Australia/Sydney" and event.due_at == _utc(datetime(2026, 8, 3, 9), SYDNEY)
    assert {_local(at, SYDNEY).strftime("%a %H:%M") for at in _times(event, LONDON, 60)} == {"Mon 09:00"}


def test_a_utc_server_with_no_zone_chosen_still_gives_the_right_next_time(client):
    """A fixed offset does not know when the person's clocks change, so a zoned series is not kept on a guess:
    it keeps its own zone."""
    body = _cal(["SUMMARY:Zoned", "DTSTART;TZID=Australia/Sydney:20260105T090000", "RRULE:FREQ=WEEKLY"],
                ["SUMMARY:Floating", "DTSTART:20260105T090000", "RRULE:FREQ=WEEKLY"])
    client.post("/reminders/import.ics", files={"file": ("c.ics", body.encode(), "text/calendar")}, data={"tz_offset_minutes": "600"})
    rows = {row["text"]: row for row in client.get("/reminders").json()}
    assert rows["Zoned"]["due_at"].startswith("2026-08-02T23:00") and rows["Zoned"]["repeat_zone"] == "Australia/Sydney"
    assert rows["Floating"]["due_at"].startswith("2026-08-02T23:00") and rows["Floating"]["recurring"] == "weekly"


def _random_rule(rng: random.Random) -> str:
    freq = rng.choice(["DAILY", "WEEKLY", "WEEKLY", "MONTHLY", "MONTHLY", "YEARLY"])
    parts = [f"FREQ={freq}"]
    if rng.random() < 0.4:
        parts.append(f"INTERVAL={rng.randint(1, 4)}")
    days = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    if freq == "WEEKLY" and rng.random() < 0.6:
        parts.append("BYDAY=" + ",".join(rng.sample(days, rng.randint(1, 3))))
        if rng.random() < 0.3:
            parts.append(f"WKST={rng.choice(['SU', 'SA', 'MO'])}")
    if freq == "MONTHLY":
        pick = rng.random()
        if pick < 0.35:
            parts.append(f"BYMONTHDAY={rng.choice([1, 15, 28, 29, 30, 31, -1, -2])}")
        elif pick < 0.6:
            parts.append(f"BYDAY={rng.choice(['1', '2', '3', '4', '-1', '5'])}{rng.choice(days)}")
        elif pick < 0.7:
            parts.append(f"BYDAY={rng.choice(days)};BYSETPOS={rng.choice([1, 2, -1])}")
    if rng.random() < 0.2:
        parts.append(f"COUNT={rng.randint(2, 900)}")
    return ";".join(parts)


@pytest.mark.parametrize("seed", range(6))
def test_random_rules_never_ring_at_a_wrong_time(seed):
    """Against dateutil walking the source zone: whatever is kept rings at its moments and no others, and what comes
    in once, comes at the next of them."""
    rng = random.Random(seed)
    zones = [LONDON, NEW_YORK, SYDNEY, SANTIAGO, ZoneInfo("Asia/Kolkata"), ZoneInfo("UTC")]
    for _ in range(80):
        source, mine, rule = rng.choice(zones), rng.choice(zones), _random_rule(rng)
        start = datetime(2024, 1, 1, rng.choice([0, 9, 12, 23]), 30) + timedelta(days=rng.randint(0, 1500))
        first = du.rrulestr(rule, dtstart=start)[0:1]
        if not first:
            continue
        #: A start the rule names, which is what every calendar writes.
        start = first[0]
        real = [_utc(at, source) for at in du.rrulestr(rule, dtstart=start).xafter(datetime(2025, 1, 1), 2000)]
        real = [at for at in real if at >= NOW][:60]
        reading = _read(["SUMMARY:r", f"DTSTART;TZID={source.key}:{start:%Y%m%dT%H%M%S}", f"RRULE:{rule}"], zone=mine)
        said = f"{rule} from {start} {source.key} read in {mine.key}"
        if not real:
            assert not reading.events, said
            continue
        event, = reading.events
        assert event.due_at == real[0], f"{said}: {event.due_at} not {real[0]}"
        if event.recurring != "none":
            got = _times(event, mine, len(real))
            assert got == real[: len(got)] and len(got) == min(len(real), len(got)), f"{said} kept {event.recurring}"
            assert len(got) == len(real) or len(real) == 60, f"{said} kept {event.recurring} ends early"
    

def test_most_random_rules_in_the_persons_own_zone_are_kept():
    """The walker is no excuse to give up: the shapes a reminder can hold arrive as repeats."""
    for rule in ("FREQ=DAILY", "FREQ=DAILY;INTERVAL=3", "FREQ=WEEKLY;BYDAY=MO,TH", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "FREQ=MONTHLY;BYMONTHDAY=-1",
                 "FREQ=MONTHLY;BYDAY=-1FR", "FREQ=MONTHLY;BYDAY=FR;BYSETPOS=2", "FREQ=YEARLY", "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR", "FREQ=DAILY;COUNT=900"):
        event = _one("DTSTART:20260102T090000", f"RRULE:{rule}")
        assert event.recurring != "none" and not event.once, rule


# --- cost: a day that never comes, and many of one UID -------------------------


@pytest.mark.parametrize(
    "rule",
    ["FREQ=DAILY;INTERVAL=7;BYDAY=TU", "FREQ=MONTHLY;BYDAY=+9MO", "FREQ=WEEKLY;BYMONTH=2;BYMONTHDAY=29;BYDAY=TU;BYSETPOS=5"],
)
@pytest.mark.parametrize("count", ["", ";COUNT=2"])
def test_a_day_that_never_comes_is_not_looked_for_up_to_the_year_9999(rule, count):
    """Each took seconds: dateutil walks on until a day is found, and neither COUNT nor UNTIL stops it (38 s for 1 KB)."""
    body = [[f"SUMMARY:o{i}", f"DTSTART:202601{5 + 7 * i:02d}T090000", f"RRULE:{rule}{count}"] for i in range(3)]
    body += [[f"SUMMARY:p{i}", f"DTSTART:2026010{5}T09000{i}", f"RRULE:{rule}{count}"] for i in range(40)]
    body.append(["SUMMARY:Good", "DTSTART:20260803T090000", "RRULE:FREQ=WEEKLY;BYDAY=MO;COUNT=3"])
    began = cpu_now()
    reading = _read(*body)
    assert cpu_now() - began < 8
    assert next(e for e in reading.events if e.text == "Good").recurring != "none"


def test_many_masters_of_one_uid_do_not_each_read_every_exception():
    masters = [["UID:one@x", f"SUMMARY:m{i}", f"DTSTART:20260803T09{i % 60:02d}00", "RRULE:FREQ=DAILY"] for i in range(3000)]
    moved = [["UID:one@x", "SUMMARY:moved", "RECURRENCE-ID:20270105T090000", f"DTSTART:20270106T09{i % 60:02d}00"] for i in range(6000)]
    began = cpu_now()
    reading = _read(*masters, *moved)
    assert cpu_now() - began < 15
    assert len(reading.events) == 9000


# --- zones a file writes itself ------------------------------------------------


@pytest.mark.parametrize("tzid,due", [("tzone://Microsoft/Utc", datetime(2030, 1, 10, 9)), ("GMT+01:00", datetime(2030, 1, 10, 8)),
                                      ("UTC-0330", datetime(2030, 1, 10, 12, 30)), ('"GMT+01:00"', datetime(2030, 1, 10, 8))])
def test_a_zone_name_with_a_colon_is_read_whole_with_or_without_quotes(tzid, due):
    assert _one(f"DTSTART;TZID={tzid}:20300110T090000").due_at == due


def _zoned(tzid: str, *events: str) -> str:
    def part(kind, start, to, rule):
        return [f"BEGIN:{kind}", f"DTSTART:{start}", "TZOFFSETFROM:+0000", f"TZOFFSETTO:{to}", *rule, f"END:{kind}"]
    zone = ["BEGIN:VTIMEZONE", f"TZID:{tzid}", *part("STANDARD", "16010101T030000", "+0545", ["RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10"]),
            *part("DAYLIGHT", "16010101T020000", "+0645", ["RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3"]), "END:VTIMEZONE"]
    #: After the event, as nothing says a zone comes first.
    return "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", *events, "END:VEVENT", *zone, "END:VCALENDAR"])


@pytest.mark.parametrize("tzid", ["Customized Time Zone", "Mine: the second"])
def test_a_zone_the_file_describes_is_used_by_its_own_offsets(tzid):
    quoted = f'"{tzid}"' if ":" in tzid else tzid
    for start, due in (("20300110T090000", datetime(2030, 1, 10, 3, 15)), ("20300710T090000", datetime(2030, 7, 10, 2, 15))):
        event, = ics_import.read(_zoned(tzid, "SUMMARY:Thing", f"DTSTART;TZID={quoted}:{start}"), 60, LONDON, now=NOW).events
        assert event.due_at == due


def test_a_repeat_in_a_described_zone_rings_at_its_moments():
    body = _zoned("Customized Time Zone", "SUMMARY:Thing", "DTSTART;TZID=Customized Time Zone:20300107T090000", "RRULE:FREQ=WEEKLY")
    event, = ics_import.read(body, 0, ZoneInfo("Asia/Kathmandu"), now=NOW).events
    assert event.due_at == datetime(2030, 1, 7, 3, 15)


@pytest.mark.parametrize("rule", ["FREQ=SECONDLY", "FREQ=YEARLY;BYDAY=9SU;BYMONTH=3", "FREQ=YEARLY;BYDAY=SU;BYMONTH=13"])
def test_a_zone_block_that_cannot_be_worked_out_is_said_not_walked(rule):
    body = _zoned("Customized Time Zone", "SUMMARY:Thing", "DTSTART;TZID=Customized Time Zone:20300107T090000").replace("FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10", rule)
    began = cpu_now()
    reading = ics_import.read(body, 0, LONDON, now=NOW)
    assert reading.events == [] and "time zone" in reading.skipped[0]["reason"] and cpu_now() - began < 2
