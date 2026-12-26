"""Source text: only for the two menu labels, which a browser draws (seen at 1366 and 390); every other test here runs the
code. A repeat the store keeps always has a day to fall on and starts when it was said to."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from tessellate.ai import composer_advice, reading, recognise_reminders as reminders
from tessellate.ai.recognise_repeats import rule_words
from tessellate.entry import manager
from tests._app_js import app_js_text

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("Pacific/Auckland"))
BROKEN = [
    "FREQ=DAILY;NOTON=0199", "FREQ=DAILY;NOTON=0230", "FREQ=WEEKLY;BYMONTH=13", "FREQ=WEEKLY;UNTIL=20271340",
    "FREQ=DAILY;INTERVAL=0", "FREQ=MONTHLY;BYMONTHDAY=45", "FREQ=WEEKLY;NOTON=" + ",".join(["1225"] * 20),
]


@pytest.mark.parametrize("rule", BROKEN)
def test_a_rule_with_no_real_day_is_kept_nowhere(client, rule):
    assert reminders.stored_repeat(rule) is None and reminders.kept_repeat(rule) == "none"
    made = client.post("/reminders", json={"text": "Bins", "due_at": "2028-02-29T09:00:00Z", "recurring": rule})
    assert made.status_code == 422


@pytest.mark.parametrize("rule", BROKEN)
def test_one_already_stored_does_not_crash_what_reads_it(rule):
    assert rule_words(rule)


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
    assert reminders.parse_reminder_text(said, NOW)["recurring"].endswith(f";NOTON={skip}")


def test_the_chats_repeat_argument_keeps_days_left_out_and_an_end():
    at = NOW.replace(tzinfo=None)
    assert reminders.repeat_in("every friday except christmas day", at) == "FREQ=WEEKLY;BYDAY=FR;NOTON=1225"
    assert reminders.repeat_in("every friday until march", at) == "FREQ=WEEKLY;UNTIL=20270228"
    assert reminders.repeat_in("now and then", at) is None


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
    ("bins every friday at 8 except christmas day", "every Friday at 08:00 except on 25 December"),
    ("gym every monday until 1 march", "every Monday until 1 March 2027"),
    ("gym every monday not in august", "every Monday except in August"),
])
def test_the_repeat_chip_says_its_limits_and_no_stray_day_stands_beside_it(said, told):
    read = reading.read(said, now=NOW.replace(tzinfo=None), context={"surface": "reminder", "locale": "en-NZ"})
    chips = [s for s in read.spans if s.rank == 0]
    assert [s.kind for s in chips] == ["recurrence"] and chips[0].read_as == told
