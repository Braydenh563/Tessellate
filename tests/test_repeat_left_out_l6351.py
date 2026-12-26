"""L-general-6351: days left out ("except bank holidays", "not in august", "last working day") and an end said by its
month ("until march") are kept where the meaning is clear, not asked."""

from datetime import date, datetime

import pytest

from tessellate.ai import recognise_reminders as reminders

NOW = datetime(2026, 12, 22, 8, 0)  # a Tuesday
DAYS = "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR"


@pytest.mark.parametrize("said, rule, first", [
    ("take bins out every friday except bank holidays", "FREQ=WEEKLY;BYDAY=FR;HOLIDAYS=NZ", date(2027, 1, 8)),
    ("standup every weekday except public holidays at 9am", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;HOLIDAYS=NZ", date(2026, 12, 22)),
    ("gym every monday not in august", "FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11,12", date(2026, 12, 28)),
    ("gym every monday but not in august and december", "FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11", date(2027, 1, 4)),
    ("call mum every sunday except christmas", "FREQ=WEEKLY;BYDAY=SU;NOTON=1225", date(2026, 12, 27)),
    ("water plants every day until march except 25 december", "FREQ=DAILY;NOTON=1225;UNTIL=20270228", date(2026, 12, 22)),
    ("pay rent on the last working day of every month", DAYS + ";BYSETPOS=-1;HOLIDAYS=NZ", date(2026, 12, 31)),
    ("invoice every last working day", DAYS + ";BYSETPOS=-1;HOLIDAYS=NZ", date(2026, 12, 31)),
    ("send report on the first business day of each month", DAYS + ";BYSETPOS=1;HOLIDAYS=NZ", date(2027, 1, 5)),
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
    "take pills every day for a few days",
])
def test_what_is_not_clear_is_still_asked(said):
    assert reminders.parse_reminder_text(said, NOW, locale="en-NZ")["ask"]
