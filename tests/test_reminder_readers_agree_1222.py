"""One table of reminder phrases, read by every reader at three clocks (the review of
2026-12-22): Quick add, `POST /reminders/parse`, chat with no model and the `set_reminder`
tool give the same day, or all of them ask. A reminder on the wrong day, or already past,
is the worst thing this app can save.

A row is (clocks, words, answer). An answer is either `due(...)`, or the words every
reader's question must hold."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo

import pytest

from tessellate.ai import commands, reading, recognise, reminder_parser
from tessellate.ai.tools._common import ToolError
from tessellate.ai.tools.reminder_rules import when_and_repeat

#: A Tuesday morning before Christmas, a Sunday close to midnight, the last afternoon of a
#: month, and the day after a February with no 29th.
CLOCKS = {
    "T": datetime(2026, 12, 22, 9, 0),
    "S": datetime(2026, 12, 27, 23, 30),
    "J": datetime(2027, 1, 31, 14, 0),
    "M": datetime(2027, 3, 1, 14, 0),
}


class Due(NamedTuple):
    at: str
    text: str
    repeat: str | None = None
    #: A day with no clock: 09:00 and flagged, except in Quick add, which asks the time.
    day_only: bool = False


LAST_DAY = "FREQ=MONTHLY;BYMONTHDAY=31"

TABLE: list[tuple[str, str, Due | str]] = [
    # 1: a day most years have not.
    ("JM", "birthday card on 29 February every year", Due("2028-02-29 09:00", "Birthday card", "FREQ=YEARLY")),
    ("JM", "call Sam on 29 February at 3pm", Due("2028-02-29 15:00", "Call Sam")),
    ("T", "birthday card on 29 February every year", "no 29 February"),
    # 2: a day of every month, however it is written.
    ("T", "pay card 31st monthly", Due("2026-12-31 09:00", "Pay card", LAST_DAY)),
    ("J", "pay card 31st monthly", Due("2027-02-28 09:00", "Pay card", LAST_DAY)),
    ("TS", "pay card 15th monthly", Due("2027-01-15 09:00", "Pay card", "monthly")),
    ("T", "monthly pay card on 31st", Due("2026-12-31 09:00", "Pay card", LAST_DAY)),
    ("T", "pay card monthly on 15th at 6pm", Due("2027-01-15 18:00", "Pay card", "monthly")),
    ("T", "pay card every month on 15th", Due("2027-01-15 09:00", "Pay card", "monthly")),
    ("TS", "pay card every month end", Due("2026-12-31 09:00", "Pay card", LAST_DAY)),
    ("T", "pay card at the end of every month", Due("2026-12-31 09:00", "Pay card", LAST_DAY)),
    ("T", "pay card on the 1st and 15th monthly", "two days"),
    # 3: a time already gone.
    ("T", "call Sam today at 5am", "has passed"),
    ("J", "call Sam this morning at 9", "has passed"),
    ("S", "call Sam at half past 7 tonight", "has passed"),
    ("S", "call Sam at 7 tonight", "has passed"),
    ("J", "pay rent at the end of the month", "What time"),
    ("J", "call Sam today", "What time"),
    ("TS", "pay rent at the end of the month", Due("2026-12-31 09:00", "Pay rent", day_only=True)),
    # 4 and 10: the hour after midnight.
    ("T", "call Sam at 00:15", Due("2026-12-23 00:15", "Call Sam")),
    ("S", "call Sam at 00:15", Due("2026-12-28 00:15", "Call Sam")),
    ("T", "call Sam at 0:15", Due("2026-12-23 00:15", "Call Sam")),
    ("T", "call Sam at quarter past midnight", Due("2026-12-23 00:15", "Call Sam")),
    ("S", "call Sam at quarter past midnight", Due("2026-12-28 00:15", "Call Sam")),
    ("T", "call Sam at half past midnight", Due("2026-12-23 00:30", "Call Sam")),
    ("T", "call Sam at ten past midnight", Due("2026-12-23 00:10", "Call Sam")),
    ("T", "call Sam at quarter to midnight", Due("2026-12-22 23:45", "Call Sam")),
    ("T", "call Sam at quarter past noon", Due("2026-12-22 12:15", "Call Sam")),
    ("T", "call Sam at quarter to noon tomorrow", Due("2026-12-23 11:45", "Call Sam")),
    ("T", "call Sam at midnight", Due("2026-12-23 00:00", "Call Sam")),
    # 5: days named with no "every".
    ("TSJ", "call Sam on monday and tuesday", "every week"),
    ("T", "gym mon wed fri 6pm", "every week"),
    ("T", "gym every monday and tuesday at 6pm", Due("2026-12-22 18:00", "Gym", "FREQ=WEEKLY;BYDAY=MO,TU")),
    # 7: a clock written another way.
    ("T", "call Sam 17.45 friday", "17.45"),
    ("T", "call Sam friday 17.45", "17.45"),
    ("T", "call Sam at 17.45 friday", Due("2026-12-25 17:45", "Call Sam")),
    ("TSJ", "call Sam 1800 tomorrow", "1800"),
    ("T", "call Sam friday 1745", "1745"),
    ("T", "call Sam 0730 tomorrow", "0730"),
    ("T", "call Sam at 25:00 tomorrow", "25:00"),
    ("T", "call Sam at 13pm tomorrow", "13pm"),
    ("T", "call Sam 3-5pm friday", Due("2026-12-25 15:00", "Call Sam")),
    ("T", "call Sam friday 3-5pm", Due("2026-12-25 15:00", "Call Sam")),
    ("T", "call Sam 3pm-5pm friday", Due("2026-12-25 15:00", "Call Sam")),
    ("T", "call Sam friday 3 to 5pm", Due("2026-12-25 15:00", "Call Sam")),
    ("T", "call Sam 11-1pm friday", Due("2026-12-25 11:00", "Call Sam")),
    ("T", "call Sam 7ish", Due("2026-12-22 19:00", "Call Sam")),
    ("S", "call Sam 7ish", Due("2026-12-28 07:00", "Call Sam")),
    ("T", "call Sam tomorrow around 7ish", Due("2026-12-23 07:00", "Call Sam")),
    ("T", "call Sam sevenish tomorrow", Due("2026-12-23 07:00", "Call Sam")),
    ("T", "call Sam at 3 or 4 tomorrow", "3 or 4"),
    ("T", "call Sam at 3-4 tomorrow", "3-4"),
    ("T", "call Sam tomorrow at 3 or 4", "3 or 4"),
    # 8: a week further on. A day of another year says its year (L-general-8501).
    ("T", "call Sam the monday after next", Due("2027-01-04 09:00", "Call Sam", day_only=True)),
    ("S", "call Sam the monday after next at 3pm", Due("2027-01-04 15:00", "Call Sam")),
    ("J", "call Sam the monday after next", Due("2027-02-08 09:00", "Call Sam", day_only=True)),
    ("T", "call Sam friday after next", "1 January 2027 or Friday 8 January 2027"),
    ("T", "call Sam the weekend after next", "2 January 2027 or Saturday 9 January 2027"),
    # 9: a repeat with an end, or with days off.
    ("T", "take bins out weekly until march", Due("2026-12-23 09:00", "Take bins out", "FREQ=WEEKLY;UNTIL=20270228")),
    ("T", "take bins out every friday for 4 weeks", Due("2026-12-25 09:00", "Take bins out", "FREQ=WEEKLY;UNTIL=20270121")),
    ("T", "take pills every day for a week", Due("2026-12-23 09:00", "Take pills", "FREQ=DAILY;UNTIL=20261229")),
    ("T", "take pills every day for the next 10 days at 9am", Due("2026-12-23 09:00", "Take pills", "FREQ=DAILY;UNTIL=20270101")),
    ("T", "call Sam every friday 5 times", Due("2026-12-25 09:00", "Call Sam", "FREQ=WEEKLY;UNTIL=20270122")),
    ("T", "take bins out every friday until 1 march", Due("2026-12-25 09:00", "Take bins out", "FREQ=WEEKLY;UNTIL=20270301")),
    ("T", "standup every weekday until 1 march at 7am", Due("2026-12-23 07:00", "Standup", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;UNTIL=20270301")),
    ("T", "take bins out every friday from 4 january to 1 march", Due("2027-01-08 09:00", "Take bins out", "FREQ=WEEKLY;UNTIL=20270301")),
    ("T", "standup every weekday except 25 december", Due("2026-12-23 09:00", "Standup", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;NOTON=1225")),
    ("T", "gym on mondays not in august", Due("2026-12-28 09:00", "Gym", "FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11,12")),
    ("T", "pay card on the last weekday of the month", Due("2026-12-31 09:00", "Pay card", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1")),
    ("T", "team call every day except friday at 9am", Due("2026-12-23 09:00", "Team call", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,SA,SU")),
    ("T", "take bins out every friday from 5 january at 8am", Due("2027-01-08 08:00", "Take bins out", "weekly")),
    # 11: the year said.
    ("TSJ", "call Sam on 1 January 2020", "has passed"),
    ("T", "call Sam on 1 January 2028 at 9am", Due("2028-01-01 09:00", "Call Sam")),
    ("T", "call Sam on January 1 2028 at 9am", Due("2028-01-01 09:00", "Call Sam")),
    # 12: the words are the person's.
    ("TSJM", "submit form B12 by 3 march", Due("2027-03-03 09:00", "Submit form B12", day_only=True)),
    # What must stay read: a figure that is no clock, and "until" with nothing repeating.
    ("T", "read 1984 tomorrow at 9am", Due("2026-12-23 09:00", "Read 1984")),
    ("T", "read chapter 3 or 4 tomorrow at 9am", Due("2026-12-23 09:00", "Read chapter 3 or 4")),
    ("T", "read pages 3-5 tomorrow at 9am", Due("2026-12-23 09:00", "Read pages 3-5")),
    ("T", "pay Sam 12.50 friday at 9am", Due("2026-12-25 09:00", "Pay Sam 12.50")),
    ("T", "read chapter 3 or 4 tomorrow", Due("2026-12-23 09:00", "Read chapter 3 or 4", day_only=True)),
    ("T", "read 1984 tomorrow", Due("2026-12-23 09:00", "Read 1984", day_only=True)),
    ("T", "practise for 2 hours every day at 5pm", Due("2026-12-22 17:00", "Practise for 2 hours", "daily")),
]

ROWS = [(clock, words, answer) for clocks, words, answer in TABLE for clock in clocks]


def _asked(got: dict | None) -> str:
    return (got or {}).get("ask") or ""


def quick(words: str, now: datetime, locale: str) -> tuple[datetime | None, str | None, str, str]:
    """(due, repeat, words, question) as the Reminders box holds them: an unsure reading is a question."""
    got = reading.read(words, now=now, context={"surface": "reminder", "locale": locale})
    sure = got.band in ("sure", "likely")
    return got.slots["due_at"] if sure else None, got.slots.get("recurring"), got.slots["text"], "" if sure else got.question or ""


def parse(words: str, now: datetime, locale: str) -> tuple[datetime | None, str | None, str, str]:
    got = reminder_parser.read_by_rule(words, now)
    return got["due_at"], got.get("recurring"), got["text"], _asked(got)


def chat(words: str, now: datetime, locale: str) -> tuple[datetime | None, str | None, str, str]:
    got = commands.read(f"remind me to {words}", now, locale)
    question = _asked(got) or got.get("unreadable") or ""
    return got["due_at"], got.get("recurring"), got["text"], question


def tool(words: str, now: datetime, locale: str) -> tuple[datetime | None, str | None, str, str]:
    try:
        due, repeat = when_and_repeat({"when": words}, now)
    except ToolError as refused:
        return None, None, "", str(refused)
    return due, None if repeat == "none" else repeat, "", ""


@pytest.mark.parametrize("locale", ["en-GB", "en-US"])
@pytest.mark.parametrize("reader", [quick, parse, chat, tool], ids=lambda f: f.__name__)
@pytest.mark.parametrize(("clock", "words", "answer"), ROWS, ids=[f"{c}-{w}" for c, w, _ in ROWS])
def test_every_reader_gives_the_same_day_or_asks(reader, locale, clock, words, answer):
    now = CLOCKS[clock]
    due, repeat, text, question = reader(words, now, locale)
    if isinstance(answer, str):
        assert due is None and answer in question, (due, question)
        return
    if answer.day_only and reader is quick:
        assert due is None and question.startswith("What time on"), (due, question)
        return
    assert not question and due is not None, question
    assert (f"{due:%Y-%m-%d %H:%M}", repeat) == (answer.at, answer.repeat)
    assert due > now
    if reader is not tool:
        assert text == answer.text


def test_hours_ahead_are_hours_on_the_night_the_clocks_change():
    """ "In 3 hours" said at 23:30 before London goes forward is 03:30, three hours on, not 02:30."""
    london = ZoneInfo("Europe/London")
    before = datetime(2027, 3, 27, 23, 30, tzinfo=london)
    for due in (reminder_parser.read_by_rule("check the oven in 3 hours", before)["due_at"], recognise.resolve("in 3 hours", before)):
        assert due - before.astimezone(timezone.utc) == timedelta(hours=3) and due.strftime("%H:%M") == "03:30"
    assert recognise.resolve("in 2 days", before).strftime("%d %H:%M") == "29 23:30"
