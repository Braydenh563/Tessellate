"""Source text: only for the two menu labels, which a browser draws (seen at 1366 and 390); every other test here runs the
code. A repeat the store keeps always has a day to fall on, starts when it was said to, and leaves in a calendar file on
the person's own clock."""

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from dateutil.rrule import rrulestr

from tessellate.ai import composer_advice, reading, recognise_reminders as reminders
from tessellate.ai.recognise_repeats import rule_words
from tessellate.ai.recognise_rules import NoDayLeft, can_fall
from tessellate.api import calendar_zones, reminder_calendar
from tessellate.entry import manager
from tests._app_js import app_js_text

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("Pacific/Auckland"))
MONTHS = ",".join(f"M{n}" for n in range(1, 13))
WORKING = "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1"
BROKEN = [
    "FREQ=DAILY;X-SKIP=0199", "FREQ=DAILY;X-SKIP=0230", f"FREQ=WEEKLY;X-SKIP={MONTHS}", "FREQ=WEEKLY;UNTIL=20271340",
    "FREQ=DAILY;INTERVAL=0", "FREQ=MONTHLY;BYMONTHDAY=45", "FREQ=WEEKLY;X-SKIP=" + ",".join(["1225"] * 20),
]


@pytest.mark.parametrize("rule", BROKEN)
def test_a_rule_with_no_real_day_is_kept_nowhere(client, rule):
    assert not can_fall(rule) and reminders.stored_repeat(rule) is None and reminders.kept_repeat(rule) == "none"
    made = client.post("/reminders", json={"text": "Bins", "due_at": "2028-02-29T09:00:00Z", "recurring": rule})
    assert made.status_code == 422


@pytest.mark.parametrize("rule", BROKEN)
def test_one_already_stored_does_not_crash_what_reads_it(rule):
    assert rule_words(rule)
    at = datetime(2027, 1, 1, 9)
    try:
        assert reminders.next_occurrence(rule, at) > at or "INTERVAL=0" in rule
    except (NoDayLeft, ValueError):
        pass


def test_a_repeat_with_no_day_left_is_refused_not_looped():
    with pytest.raises(NoDayLeft):
        reminders.next_occurrence(f"FREQ=WEEKLY;X-SKIP={MONTHS}", datetime(2027, 1, 4, 9))


def test_leaving_out_every_month_is_asked():
    said = "gym every monday except january, february, march, april, may, june, july, august, september, october, november, december"
    assert reminders.parse_reminder_text(said, NOW)["ask"]


@pytest.mark.parametrize("said, first", [
    ("pay rent on the last working day of every month from 1 june", date(2027, 6, 30)),
    ("pay rent on the last working day of every month except december starting 1 march", date(2027, 3, 31)),
    ("pay rent on the last working day of every month", date(2026, 12, 31)),
])
def test_a_repeat_with_days_left_out_starts_when_it_is_said_to(said, first):
    assert reminders.parse_reminder_text(said, NOW, locale="en-NZ")["due_at"].date() == first


@pytest.mark.parametrize("said, skip", [
    ("standup every weekday except christmas day and new year's day", "1225,0101"),
    ("standup every weekday except christmas, boxing day", "1225,1226"),
    ("standup every weekday except new year\u2019s day", "0101"),
])
def test_holidays_are_named_as_people_name_them(said, skip):
    assert reminders.parse_reminder_text(said, NOW)["recurring"].endswith(f";X-SKIP={skip}")


def test_the_chats_repeat_argument_keeps_days_left_out_and_an_end():
    at = NOW.replace(tzinfo=None)
    assert reminders.repeat_in("every friday except christmas day", at) == "FREQ=WEEKLY;X-SKIP=1225"
    assert reminders.repeat_in("every friday until march", at) == "FREQ=WEEKLY;UNTIL=20270228"
    assert reminders.repeat_in("now and then", at) is None


# --- the calendar file, on the person's own clock -------------------------------


def _reminder(due: datetime, rule: str, **extra):
    return SimpleNamespace(**{"id": 1, "due_at": due.astimezone(timezone.utc).replace(tzinfo=None), "recurring": rule, "repeat_day": None,
                              "end_at": None, "kind": "reminder", "text": "Bins", "priority": "normal", "description": "", "entry_id": None,
                              "location": "", "done": False, "alert_minutes": 0, **extra})


@pytest.fixture
def on_clock(monkeypatch):
    def use(name: str):
        def there(stored):
            return (stored if stored.tzinfo else stored.replace(tzinfo=timezone.utc)).astimezone(ZoneInfo(name))

        monkeypatch.setattr(calendar_zones, "loaded_users_clock", there)
        monkeypatch.setattr(reminder_calendar, "loaded_users_clock", there)
        return ZoneInfo(name)
    return use


def _as_a_calendar_reads_it(lines: list[str], zone: ZoneInfo, until: datetime) -> list[datetime]:
    """The days another program finds in the file, as RFC 5545 has them: the rule on the start's own wall clock."""
    held = {line.split(":", 1)[0].split(";")[0]: line.split(":", 1) for line in lines}
    assert held["DTSTART"][0] == f"DTSTART;TZID={zone.key}"
    start = datetime.strptime(held["DTSTART"][1], "%Y%m%dT%H%M%S").replace(tzinfo=zone)
    out = [datetime.strptime(v, "%Y%m%dT%H%M%S").replace(tzinfo=zone) for v in held["EXDATE"][1].split(",")] if "EXDATE" in held else []
    return [at for at in rrulestr(held["RRULE"][1], dtstart=start).between(start, until, inc=True) if at not in out]


@pytest.mark.parametrize("name", ["Pacific/Auckland", "Asia/Tokyo", "America/New_York", "Europe/London"])
@pytest.mark.parametrize("rule, first", [
    ("FREQ=WEEKLY;BYDAY=MO", (2027, 1, 4)),
    ("FREQ=WEEKLY;BYDAY=MO,WE;X-SKIP=0106;UNTIL=20270531", (2027, 1, 4)),
    ("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", (2027, 1, 29)),
    ("monthly", (2027, 1, 31)),
])
def test_another_calendar_finds_the_days_the_app_does(on_clock, name, rule, first):
    zone = on_clock(name)
    due = datetime(*first, 8, 0, tzinfo=zone)
    lines = reminder_calendar.ics_event(None, _reminder(due, rule), "20270101T000000Z")
    last = due + timedelta(days=300)
    ours, at = [], due.replace(tzinfo=None)
    while at <= last.replace(tzinfo=None) and not reminders.past_end(rule, at):
        ours.append(at)
        at = reminders.next_occurrence(rule, at, due.day)
    theirs = [t.replace(tzinfo=None) for t in _as_a_calendar_reads_it(lines, zone, last)]
    assert theirs == ours and all(t.hour == 8 for t in theirs)


@pytest.mark.parametrize("name, parts", [("Pacific/Auckland", 2), ("Asia/Tokyo", 1), ("Europe/London", 2), ("Africa/Casablanca", 3)])
def test_the_file_says_its_zone(name, parts):
    lines = calendar_zones.zone_lines(name, 2027)
    assert lines[:2] == ["BEGIN:VTIMEZONE", f"TZID:{name}"] and lines[-1] == "END:VTIMEZONE"
    assert sum(line.startswith("DTSTART:") for line in lines) >= parts
    assert ("RRULE" in "".join(lines)) == (name in ("Pacific/Auckland", "Europe/London"))


def test_a_repeat_of_whole_days_is_days_all_through(on_clock):
    zone = on_clock("Pacific/Auckland")
    due = datetime(2027, 1, 4, tzinfo=zone)
    end = datetime(2027, 1, 4, 23, 59, tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)
    whole = _reminder(due, "FREQ=WEEKLY;X-SKIP=0111;UNTIL=20270301", kind="event", end_at=end)
    lines = reminder_calendar.ics_event(None, whole, "20270101T000000Z")
    if "DTSTART;VALUE=DATE:20270104" not in lines:
        pytest.fail(f"not written as days: {lines}")
    assert "DTEND;VALUE=DATE:20270105" in lines and "EXDATE;VALUE=DATE:20270111" in lines
    assert "RRULE:FREQ=WEEKLY;UNTIL=20270301" in lines


def test_the_menu_says_what_a_providers_page_leaves_behind():
    js = app_js_text()
    assert "(days left out stay in)" in js and "(once, no repeat)" in js


# --- "what should I revise first?" ----------------------------------------------


def test_ticked_and_work_lines_are_not_revision_advice(session):
    manager.create_entry(session, "# Budget\n\nReview the first draft of the budget. Study the first chapter.")
    manager.create_entry(session, "# Old list\n\n- [x] Revise algebra first")
    manager.create_entry(session, "# To do\n\n- [ ] Revise optics first, then waves")
    session.commit()
    said = composer_advice.answer(session, "what should I revise first?", datetime(2026, 8, 1, 9, tzinfo=timezone.utc))
    assert "Revise optics first, then waves" in said and "[ ]" not in said
    assert "budget" not in said.lower() and "algebra" not in said and "chapter" not in said


# --- the chips under the words --------------------------------------------------


@pytest.mark.parametrize("said, told", [
    ("bins every friday at 8 except christmas day", "every Friday at 08:00, not on 25 December"),
    ("gym every monday until 1 march", "every Monday until 1 March 2027"),
    ("gym every monday not in august", "every Monday, not in August"),
])
def test_the_repeat_chip_says_its_limits_and_no_stray_day_stands_beside_it(said, told):
    read = reading.read(said, now=NOW.replace(tzinfo=None), context={"surface": "reminder", "locale": "en-NZ"})
    chips = [s for s in read.spans if s.rank == 0]
    assert [s.kind for s in chips] == ["recurrence"] and chips[0].read_as == told
