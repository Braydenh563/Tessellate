"""L-general-6351: days left out ("except bank holidays", "not in august", "last working day") and an end said by its
month ("until march") are kept where the meaning is clear, not asked."""

from datetime import date, datetime

import pytest

from tessellate.ai import recognise_reminders as reminders
from tessellate.ai.recognise_repeats import rule_words

NOW = datetime(2026, 12, 22, 8, 0)  # a Tuesday
DAYS = "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR"


@pytest.mark.parametrize("said, rule, first", [
    ("take bins out every friday except bank holidays", "FREQ=WEEKLY;X-SKIP=NZ", date(2027, 1, 8)),
    ("standup every weekday except public holidays at 9am", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;X-SKIP=NZ", date(2026, 12, 22)),
    ("gym every monday not in august", "FREQ=WEEKLY;X-SKIP=M8", date(2026, 12, 28)),
    ("gym every monday but not in august and december", "FREQ=WEEKLY;X-SKIP=M8,M12", date(2027, 1, 4)),
    ("call mum every sunday except christmas", "FREQ=WEEKLY;X-SKIP=1225", date(2026, 12, 27)),
    ("water plants every day until march except 25 december", "FREQ=DAILY;X-SKIP=1225;UNTIL=20270228", date(2026, 12, 22)),
    ("pay rent on the last working day of every month", DAYS + ";BYSETPOS=-1;X-SKIP=NZ", date(2026, 12, 31)),
    ("invoice every last working day", DAYS + ";BYSETPOS=-1;X-SKIP=NZ", date(2026, 12, 31)),
    ("send report on the first business day of each month", DAYS + ";BYSETPOS=1;X-SKIP=NZ", date(2027, 1, 5)),
    ("take bins out weekly until march", "FREQ=WEEKLY;UNTIL=20270228", date(2026, 12, 22)),
    ("gym every friday until end of march", "FREQ=WEEKLY;UNTIL=20270331", date(2026, 12, 25)),
    ("gym every friday from january to march", "FREQ=WEEKLY;UNTIL=20270331", date(2027, 1, 1)),
    ("gym every friday till christmas", "FREQ=WEEKLY;UNTIL=20261225", date(2026, 12, 25)),
])
def test_it_is_kept(said, rule, first):
    read = reminders.parse_reminder_text(said, NOW, locale="en-NZ")
    assert not read.get("ask") and read["recurring"] == rule and reminders.STORED_RULE.fullmatch(rule)
    assert read["due_at"].date() == first
    assert not {"except", "until", "not", "holidays", "working"} & set(read["text"].lower().split())


@pytest.mark.parametrize("said", [
    "gym every monday except term time",
    "gym every monday in august",
    "gym every week until summer",
    "take pills every day for a few days",
])
def test_what_is_not_clear_is_still_asked(said):
    assert reminders.parse_reminder_text(said, NOW, locale="en-NZ")["ask"]


def test_holidays_with_no_country_are_asked():
    assert reminders.parse_reminder_text("bins every friday except bank holidays", NOW)["ask"]


def test_the_next_time_steps_over_what_is_left_out():
    def after(rule, at):
        return reminders.next_occurrence(rule, at).date()

    assert after("FREQ=WEEKLY;X-SKIP=M8", datetime(2027, 7, 26, 9)) == date(2027, 9, 6)
    assert after("FREQ=DAILY;X-SKIP=1225", datetime(2027, 12, 24, 9)) == date(2027, 12, 26)
    assert after(DAYS + ";BYSETPOS=-1;X-SKIP=NZ", datetime(2027, 11, 30, 9)) == date(2027, 12, 31)
    # 31 January 2027 is a Sunday
    assert after(DAYS + ";BYSETPOS=-1", datetime(2026, 12, 31, 9)) == date(2027, 1, 29)


def test_it_is_said_back():
    said = rule_words("FREQ=WEEKLY;X-SKIP=NZ,1225,M8;UNTIL=20270301")
    assert said == "every week until 1 March 2027, not on public holidays or 25 December, not in August"
    assert rule_words(DAYS + ";BYSETPOS=-1;X-SKIP=NZ") == "every last working day of the month"


@pytest.mark.parametrize("rule", ["FREQ=WEEKLY;X-SKIP=NZ,M8", DAYS + ";BYSETPOS=-1;X-SKIP=NZ", "monthly", "yearly-none"])
def test_the_calendar_file_says_it_and_reads_back(client, rule):
    if rule == "yearly-none":
        rule = "FREQ=YEARLY"
    made = client.post("/reminders", json={"text": "Bins", "due_at": "2028-02-29T09:00:00Z", "recurring": rule})
    assert made.status_code in (200, 201), made.text
    ics = client.get(f"/reminders/{made.json()['id']}/export.ics").text.replace("\r\n ", "")
    if "BYSETPOS" in rule:
        assert "RRULE:FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1" in ics
    if "M8" in rule:
        assert "BYMONTH=1,2,3,4,5,6,7,9,10,11,12" in ics and "EXDATE:" in ics
    client.delete(f"/reminders/{made.json()['id']}")
    back = client.post("/reminders/import.ics", files={"file": ("r.ics", ics.encode(), "text/calendar")}, data={"tz_offset_minutes": "0"})
    assert back.status_code == 200 and back.json()["added"] + back.json()["updated"], back.text
    assert client.get("/reminders").json()[0]["recurring"] == rule
