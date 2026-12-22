"""Reminder phrases a person says every day, saved on the right day at the right
time (audits b1, b2, c1, c2 and a1, 2026-12-22).

Every row was saved wrong before: the wrong day, the wrong hour, half a repeat,
or time words left in the reminder's own words. The clock is fixed: Tuesday
22 December 2026, 03:20."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands, reading, recognise as rec, recognise_reminders as rec_reminders, reminder_parser
from tessellate.entry import timewords

NOW = datetime(2026, 12, 22, 3, 20)


def _at(said: str) -> datetime:
    return datetime.strptime(said, "%Y-%m-%d %H:%M")


#: (what is typed, the reminder's words, when it is first due, the stored repeat)
REPEATS = [
    ("gym every monday and thursday at 6pm", "Gym", "2026-12-24 18:00", "FREQ=WEEKLY;BYDAY=MO,TH"),
    ("gym every mon, wed and fri at 6am", "Gym", "2026-12-23 06:00", "FREQ=WEEKLY;BYDAY=MO,WE,FR"),
    ("bins every tuesday and friday", "Bins", "2026-12-22 09:00", "FREQ=WEEKLY;BYDAY=TU,FR"),
    ("gym on mondays and thursdays at 6pm", "Gym", "2026-12-24 18:00", "FREQ=WEEKLY;BYDAY=MO,TH"),
    ("gym every monday to friday at 6am", "Gym", "2026-12-22 06:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
    ("water the fern every second day at 8am", "Water the fern", "2026-12-22 08:00", "FREQ=DAILY;INTERVAL=2"),
    ("call gran every third day at 5pm", "Call gran", "2026-12-22 17:00", "FREQ=DAILY;INTERVAL=3"),
    ("bins on the second tuesday of every month at 7pm", "Bins", "2027-01-12 19:00", "FREQ=MONTHLY;BYDAY=2TU"),
    ("standup every day except friday at 9am", "Standup", "2026-12-22 09:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,SA,SU"),
    ("standup every weekday but not friday at 9am", "Standup", "2026-12-22 09:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH"),
    ("walk every day apart from weekends at 8am", "Walk", "2026-12-22 08:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
    ("review every last friday of the month", "Review", "2026-12-25 09:00", "FREQ=MONTHLY;BYDAY=-1FR"),
    ("pay rent on the 1st of every month at 9am", "Pay rent", "2027-01-01 09:00", "monthly"),
    ("pay rent on the first of every month", "Pay rent", "2027-01-01 09:00", "monthly"),
    ("water the plants on the 15th of each month at 9am", "Water the plants", "2027-01-15 09:00", "monthly"),
    ("gym on the 3rd of every month at 7pm", "Gym", "2027-01-03 19:00", "monthly"),
    ("bins on the 31st of every month", "Bins", "2026-12-31 09:00", "FREQ=MONTHLY;BYMONTHDAY=31"),
    ("bins on the last day of every month", "Bins", "2026-12-31 09:00", "FREQ=MONTHLY;BYMONTHDAY=31"),
    ("call gran once a week on sunday at 5pm", "Call gran", "2026-12-27 17:00", "weekly"),
    ("stretch every weekday at 7am", "Stretch", "2026-12-22 07:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
    ("bins every other tuesday at 7pm", "Bins", "2026-12-22 19:00", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU"),
    ("pay rent every month on the 1st at 9am", "Pay rent", "2027-01-01 09:00", "monthly"),
]

DAYS = [
    ("call mum a week on friday", "Call mum", "2027-01-01 09:00"),
    ("call mum a week on friday at 3pm", "Call mum", "2027-01-01 15:00"),
    ("call mum friday week", "Call mum", "2027-01-01 09:00"),
    ("call mum at 3pm friday week", "Call mum", "2027-01-01 15:00"),
    ("call mum a week tomorrow", "Call mum", "2026-12-30 09:00"),
    ("call mum two weeks on friday", "Call mum", "2027-01-08 09:00"),
    ("buy presents three days before christmas at 9am", "Buy presents", "2026-12-22 09:00"),
    ("pay the bill the day before christmas", "Pay the bill", "2026-12-24 09:00"),
    ("call mum 3 days after christmas", "Call mum", "2026-12-28 09:00"),
    ("book mot 2 weeks before 1 march", "Book mot", "2027-02-15 09:00"),
    ("report the week after next on tuesday", "Report", "2027-01-05 09:00"),
    ("pack day after tomorrow", "Pack", "2026-12-24 09:00"),
    ("pay rent on the 1st of the month at 9am", "Pay rent", "2027-01-01 09:00"),
    ("bins on the last day of the month", "Bins", "2026-12-31 09:00"),
]

CLOCKS = [
    ("call mum at 7 tonight", "Call mum", "2026-12-22 19:00"),
    ("call mum tonight at 7", "Call mum", "2026-12-22 19:00"),
    ("call mum at 7 this evening", "Call mum", "2026-12-22 19:00"),
    ("call mum at 5 this morning", "Call mum", "2026-12-22 05:00"),
    ("call mum at 4 this afternoon", "Call mum", "2026-12-22 16:00"),
    ("call mum at half eight tomorrow", "Call mum", "2026-12-23 08:30"),
    ("call mum half eight tomorrow", "Call mum", "2026-12-23 08:30"),
    ("call mum tomorrow at half five", "Call mum", "2026-12-23 17:30"),
    ("call mum tomorrow at 5.30pm", "Call mum", "2026-12-23 17:30"),
    ("call mum tomorrow at 5.30", "Call mum", "2026-12-23 17:30"),
    ("leave at 5.30pm", "Leave", "2026-12-22 17:30"),
    ("check the starter in the morning", "Check the starter", "2026-12-22 09:00"),
    ("check the starter tomorrow in the evening", "Check the starter", "2026-12-23 18:00"),
]


@pytest.mark.parametrize(("typed", "text", "due", "repeat"), REPEATS)
def test_a_repeat_keeps_every_day_said(typed, text, due, repeat):
    parsed = reminder_parser.read_by_rule(typed, NOW)
    assert (parsed["text"], parsed["due_at"], parsed.get("recurring")) == (text, _at(due), repeat)


@pytest.mark.parametrize(("typed", "text", "due"), DAYS + CLOCKS)
def test_a_day_or_a_clock_is_the_one_said(typed, text, due):
    parsed = reminder_parser.read_by_rule(typed, NOW)
    assert (parsed["text"], parsed["due_at"], parsed.get("recurring")) == (text, _at(due), None)


@pytest.mark.parametrize(("typed", "text", "due", "repeat"), REPEATS + [(*row, None) for row in DAYS + CLOCKS])
def test_quick_add_shows_one_time_and_the_same_one(typed, text, due, repeat):
    """The chips and the saved time are one reading: "at 7 tonight" showed 07:00 and 20:00 side by side."""
    read = reading.read(typed, now=NOW, context={"surface": "reminder", "locale": "en-GB"})
    assert (read.slots["text"], read.slots["due_at"], read.slots.get("recurring")) == (text, _at(due), repeat)
    clocks = {s.value.strftime("%H:%M") for s in read.spans if s.rank == 0 and s.kind in ("time", "datetime")}
    assert clocks <= {_at(due).strftime("%H:%M")}


#: What could be two things, or cannot be kept: nothing is due until it is answered.
ASKED = [
    ("pay card on the 5th and 20th", "two days"),
    ("pay card on the 5th and 20th of every month at 9am", "two days"),
    ("call mum on friday or saturday", "two days"),
    ("swim twice a week", "twice a week"),
    ("stretch every 2 hours", "every 2 hours"),
    ("stretch every hour", "every hour"),
    ("take the pills three times a day", "three times a day"),
    ("buy presents three weeks before christmas", "has passed"),
]


@pytest.mark.parametrize(("typed", "says"), ASKED)
def test_a_time_that_could_be_two_things_is_asked(typed, says):
    parsed = reminder_parser.read_by_rule(typed, NOW)
    assert parsed["due_at"] is None and says in parsed["ask"]
    read = reading.read(typed, now=NOW, context={"surface": "reminder", "locale": "en-GB"})
    assert read.slots["due_at"] is None and read.band not in ("sure", "likely") and says in read.question


@pytest.mark.parametrize(("typed", "says", "times"), [
    ("take the pills tomorrow at 9 and again at 5", "two times", ("at 09:00", "at 17:00")),
    ("call mum tomorrow and pay rent on friday", "two days", ("Call mum", "Pay rent")),
])
def test_two_reminders_in_one_line_are_asked_and_quick_add_names_both(typed, says, times):
    """What to do with one reminder is asked; Quick add's field names the two it would make (finding 14)."""
    parsed = reminder_parser.read_by_rule(typed, NOW)
    assert parsed["due_at"] is None and says in parsed["ask"]
    read = reading.read(typed, now=NOW, context={"surface": "reminder", "locale": "en-GB"})
    assert read.slots["due_at"] is None and read.band not in ("sure", "likely")
    assert read.question.startswith("That is two reminders") and all(words in read.question for words in times)


@pytest.mark.parametrize(("typed", "repeat"), [
    ("gym mon wed fri 6am", "FREQ=WEEKLY;BYDAY=MO,WE,FR"),
    ("lunch on monday and tuesday at 12", "FREQ=WEEKLY;BYDAY=MO,TU"),
    ("gym monday to friday at 6am", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
])
def test_days_with_no_every_are_shown_as_a_repeat_and_asked(typed, repeat):
    """"mon wed fri" is most likely a habit, and may be three days: shown, and asked once."""
    read = reading.read(typed, now=NOW, context={"surface": "reminder", "locale": "en-GB"})
    assert read.slots["recurring"] == repeat and read.slots["due_at"] and read.band == "unsure"
    assert "every week" in read.question


#: The readings that were right, and must stay.
KEPT = [
    ("call mum on the 15th", "Call mum", "2027-01-15 09:00", None),
    ("do it in a week on friday", "Do it", "2027-01-01 09:00", None),
    ("dentist friday 9", "Dentist", "2026-12-25 09:00", None),
    ("weekly review every friday at 4pm", "Weekly review", "2026-12-25 16:00", "weekly"),
    ("buy half a dozen eggs tomorrow", "Buy half a dozen eggs", "2026-12-23 09:00", None),
    ("book the 2 week trip on friday", "Book the 2 week trip", "2026-12-25 09:00", None),
    ("clean every weekend", "Clean", "2026-12-26 09:00", "FREQ=WEEKLY;BYDAY=SA,SU"),
]


@pytest.mark.parametrize(("typed", "text", "due", "repeat"), KEPT)
def test_what_was_right_stays_right(typed, text, due, repeat):
    parsed = reminder_parser.read_by_rule(typed, NOW)
    assert (parsed["text"], parsed["due_at"], parsed.get("recurring")) == (text, _at(due), repeat)


def test_an_early_alert_is_still_an_alert():
    parsed = reminder_parser.read_by_rule("dentist friday at 3pm, alert me 1 day before", NOW)
    assert (parsed["due_at"], parsed["alert_minutes"]) == (_at("2026-12-25 15:00"), 1440)


def test_a_price_is_not_a_clock():
    kinds = {s.kind for s in rec.recognise("sold at 5.30 each", now=NOW) if s.rank == 0}
    assert "time" not in kinds and "datetime" not in kinds


@pytest.mark.parametrize(("typed", "text", "due", "repeat"), [
    ("every weekday at 7am remind me to stretch", "Stretch", "2026-12-22 07:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
    ("remind me to stretch every weekday at 7am", "Stretch", "2026-12-22 07:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
    ("remind me at 7 tonight to call mum", "Call mum", "2026-12-22 19:00", None),
    ("nudge me tomorrow about the passport", "The passport", "2026-12-23 09:00", None),
    ("remind me to check the starter in the morning", "Check the starter", "2026-12-22 09:00", None),
])
def test_chat_reads_the_same_reminder(typed, text, due, repeat):
    act = commands.read(typed, NOW, "en-GB")
    assert act and act["intent"] == "reminder"
    assert (act["text"], act["due_at"], act.get("recurring")) == (text, _at(due), repeat)


def test_chat_asks_what_it_cannot_tell():
    act = commands.read("remind me to pay the card on the 5th and 20th", NOW, "en-GB")
    assert act["due_at"] is None and "two days" in act["ask"]


@pytest.mark.parametrize("said", ["bins every second tuesday at 7pm", "remind me to put the bins out every 2nd tuesday at 7pm"])
def test_every_second_tuesday_is_asked_about(said):
    """Every two weeks to some, the month's second to others: neither is guessed."""
    read = reading.read(said, now=NOW, context={"locale": "en-GB", **({} if "remind" in said else {"surface": "reminder"})})
    assert read.slots["due_at"] is None and "every other Tuesday" in read.question


@pytest.mark.parametrize(("said", "first", "last"), [
    ("what did I write last october", "2026-10-01", "2026-10-31"),
    ("how much did I spend last march?", "2026-03-01", "2026-03-31"),
    ("notes from last december", "2025-12-01", "2025-12-31"),
    ("my notes from last may", "2026-05-01", "2026-05-31"),
    ("what is on next march", "2027-03-01", "2027-03-31"),
    ("anything this october", "2026-10-01", "2026-10-31"),
    ("notes since last october", "2026-10-01", "2026-12-22"),
])
def test_a_pointed_month_is_a_month_window(said, first, last):
    """"last october" and "last march" were read as no window at all, so the question searched every note."""
    spans = [s for s in rec.recognise(said, now=NOW, locale="en-GB", tense="past") if s.kind == "range"]
    assert [(str(s.value[0]), str(s.value[1])) for s in spans] == [(first, last)]


@pytest.mark.parametrize("said", ["the last may be late", "this may help", "this march was long", "the last october sale"])
def test_a_verb_or_a_walk_is_no_month(said):
    assert not [s for s in rec.recognise(said, now=NOW, locale="en-GB", tense="past") if s.kind == "range"]


#: Audit a3: an hour written 24-hour, with its zero, is that hour. "at 6:30" keeps the bare-hour guess.
@pytest.mark.parametrize(("said", "words", "due"), [
    ("Wake up call tomorrow at 05:30", "Wake up call", "2026-12-23 05:30"),
    ("Airport taxi on 3 Jan at 04:10", "Airport taxi", "2027-01-03 04:10"),
    ("gym 06:00", "Gym", "2026-12-22 06:00"),
    ("call mum at 01:15", "Call mum", "2026-12-23 01:15"),
    ("flight at 05:15 on friday", "Flight", "2026-12-25 05:15"),
    ("swim between 05:00 and 06:00 tomorrow", "Swim", "2026-12-23 05:00"),
    ("call mum at 6:30", "Call mum", "2026-12-22 18:30"),
    ("film tonight at 08:30", "Film", "2026-12-22 20:30"),
    ("tea this afternoon at 04:00", "Tea", "2026-12-22 16:00"),
    ("meet at 03:00 pm", "Meet", "2026-12-22 15:00"),
])
def test_an_hour_written_with_its_zero_is_that_hour(said, words, due):
    parsed = rec_reminders.parse_reminder_text(said, NOW)
    assert (parsed["text"], parsed["due_at"]) == (words, _at(due)), said


def test_a_repeat_and_a_run_together_clock_keep_the_early_hour():
    assert rec_reminders.parse_reminder_text("pills every day at 05:30", NOW)["due_at"] == _at("2026-12-22 05:30")
    assert commands.read("remind me to call bob at 0530 tomorrow", NOW)["due_at"] == _at("2026-12-23 05:30")


def test_a_note_s_early_clock_is_the_morning():
    """The date chip on a meeting note the app wrote itself: "date: 2026-12-22 03:50" said 3:50 PM."""
    (found,) = timewords.find("date: 2026-12-22 03:50", NOW)
    assert (found.time.hour, found.time.minute) == (3, 50)


#: Audit a2: a day no calendar has is asked about, and its words leave the title.
@pytest.mark.parametrize(("said", "words", "named"), [
    ("lunch with Sam on 31 February at noon", "Lunch with Sam", "31 February"),
    ("lunch on 31 June at noon", "Lunch", "31 June"),
    ("call bob on feb 30th at 9am", "Call bob", "30 February"),
    ("pay on 31/04 at 9", "Pay", "31 April"),
    ("pay rent on 2027-02-30 at 9am", "Pay rent", "30 February"),
    ("call on 29 feb at 3pm", "Call", "29 February in 2027"),
])
def test_a_day_no_calendar_has_is_asked_about(said, words, named):
    parsed = rec_reminders.parse_reminder_text(said, NOW)
    assert parsed["due_at"] is None and parsed["text"] == words, parsed
    assert parsed["ask"] == f"There is no {named}. Which day should it remind you?"


@pytest.mark.parametrize(("said", "due"), [
    ("call on 29 feb 2028 at 3pm", "2028-02-29 15:00"),
    ("pay on 31/12 at 9am", "2026-12-31 09:00"),
    ("pay on 12/31 at 9am", "2026-12-31 09:00"),
    ("split it 50/50 at 5pm", "2026-12-22 17:00"),
])
def test_a_real_day_or_a_fraction_is_not_asked_about(said, due):
    assert rec_reminders.parse_reminder_text(said, NOW)["due_at"] == _at(due)
