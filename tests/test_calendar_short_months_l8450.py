"""L-general-8450: a monthly repeat on the 29th to 31st, or a yearly 29 February, is exported so a calendar app keeps the
short months, on the app's own days, and reading the file back gives the same repeat."""

from datetime import date, datetime

import pytest
from dateutil.rrule import rrulestr

from tessellate.ai import recognise_reminders as reminders
from tessellate.api.reminder_calendar import calendar_repeat


@pytest.mark.parametrize("stored, first", [
    ("monthly", datetime(2026, 1, 31, 9)),
    ("monthly", datetime(2026, 1, 29, 9)),
    ("monthly", datetime(2026, 1, 30, 9)),
    ("monthly", datetime(2026, 3, 15, 9)),
    ("FREQ=MONTHLY;BYMONTHDAY=31", datetime(2026, 1, 31, 9)),
    ("FREQ=MONTHLY;INTERVAL=2;BYMONTHDAY=30", datetime(2026, 2, 28, 9)),
    ("FREQ=YEARLY", datetime(2024, 2, 29, 9)),
])
def test_a_calendar_gets_the_apps_days(stored, first):
    rule = calendar_repeat(stored, first.date())
    theirs = [d.date() for d in rrulestr(f"RRULE:{rule}", dtstart=first)[:48]]
    ours, at = [first.date()], first
    anchor = first.day if first.day > 28 else None
    for _ in range(47):
        at = reminders.next_occurrence(stored, at, anchor)
        ours.append(at.date())
    assert theirs == ours and len({(d.year, d.month) for d in theirs}) == 48


@pytest.mark.parametrize("stored, first, back", [
    ("monthly", date(2026, 1, 31), "FREQ=MONTHLY;BYMONTHDAY=31"),
    ("FREQ=MONTHLY;BYMONTHDAY=30", date(2026, 1, 30), "FREQ=MONTHLY;BYMONTHDAY=30"),
    ("FREQ=YEARLY", date(2024, 2, 29), "FREQ=YEARLY"),
    ("FREQ=WEEKLY;BYDAY=MO;UNTIL=20270301", date(2027, 1, 4), "FREQ=WEEKLY;BYDAY=MO;UNTIL=20270301"),
])
def test_read_back_without_our_own_line_it_is_the_same_repeat(stored, first, back):
    assert reminders.stored_repeat(calendar_repeat(stored, first)) == back
