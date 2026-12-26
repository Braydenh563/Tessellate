"""The one true fact a greeting names (L-chat-954, L-chat-1106): its order, and that nothing true is no fact."""

from datetime import datetime
from types import SimpleNamespace

from tessellate.ai import greeting_fact as gf
from tessellate.ai import greeting_reply as gr

#: A fixed clock: Sunday 20 December 2026, 10:30.
NOW = datetime(2026, 12, 20, 10, 30)


def _row(text, due, done=False):
    return {"text": text, "due_at": due, "done": done}


def test_overdue_comes_before_due_today():
    rows = [_row("Pay rent", datetime(2026, 12, 20, 18, 0)), _row("Call the bank", datetime(2026, 12, 19, 9, 0))]
    fact = gf._reminder_fact(rows, NOW)
    assert (fact.kind, fact.text) == ("overdue", "\u201cCall the bank\u201d was due yesterday.")


def test_the_most_recently_overdue_is_the_one_named():
    rows = [_row("Old", datetime(2026, 12, 1, 9, 0)), _row("Newer", datetime(2026, 12, 17, 9, 0))]
    assert gf._reminder_fact(rows, NOW).text == "\u201cNewer\u201d was due on Thursday."


def test_due_today_names_the_next_one_and_its_time():
    rows = [_row("Pay rent", datetime(2026, 12, 20, 18, 0)), _row("Stand up", datetime(2026, 12, 20, 9, 0))]
    fact = gf._reminder_fact(rows, NOW)
    assert (fact.kind, fact.text) == ("due_today", "\u201cPay rent\u201d is due at 6pm.")


def test_a_done_reminder_and_a_future_one_are_no_fact():
    rows = [_row("Done", datetime(2026, 12, 19, 9, 0), done=True), _row("Later", datetime(2026, 12, 28, 9, 0))]
    assert gf._reminder_fact(rows, NOW) is None


def test_a_milestone_is_said_only_when_reached_exactly():
    assert gf._milestone_fact(SimpleNamespace(streak=30, total=12)).text == "Today is day 30 of your capture streak."
    assert gf._milestone_fact(SimpleNamespace(streak=3, total=500)).text == "Your notebook now holds 500 notes."
    assert gf._milestone_fact(SimpleNamespace(streak=3, total=12)) is None


def test_the_reply_check_wants_the_fact_named_no_question_and_few_words():
    fact = "\u201cCall the bank\u201d was due yesterday."
    assert gr.acceptable("Good morning, and the bank call was due yesterday", ".", fact)
    assert not gr.acceptable("Good morning", ".", fact)
    assert not gr.acceptable("Was the bank call due yesterday", "?", fact)
    assert not gr.acceptable("Good morning and the bank call was due yesterday so please do ring them", ".", fact)
    assert gr.acceptable("Good morning", ".")


def _evening():
    """8.30 on the evening of the 21st in New York: already the 22nd in UTC."""
    from datetime import timedelta, timezone

    return datetime(2026, 12, 21, 20, 30, tzinfo=timezone(timedelta(hours=-5)))


def test_the_day_and_the_hour_are_the_person_s_not_utc():
    """Seen 2026-12-22: in the evening a reminder due that afternoon "was due yesterday", one for 9pm was "due at 2am", and
    the dashboard's digest and hero gave different counts."""
    from tessellate.ai import due_summary

    afternoon = _row("Pay rent", datetime(2026, 12, 21, 20, 0))
    tonight = _row("Take pills", datetime(2026, 12, 22, 2, 0))
    before = _row("Old", datetime(2026, 12, 21, 3, 0))
    assert gf._reminder_fact([afternoon, tonight], _evening()).text == "\u201cTake pills\u201d is due at 9pm."
    counted = due_summary.of([afternoon, tonight, before], _evening())
    assert (counted.today, counted.overdue, counted.later) == (2, 1, 0)


def test_a_note_s_day_is_the_person_s(session, monkeypatch):
    from zoneinfo import ZoneInfo

    from tessellate.core.database import Entry
    from tessellate.repo import voice

    monkeypatch.setattr(voice, "loaded_users_clock", lambda at: at.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo("America/New_York")))
    note = Entry(content="Evening note", created_at=datetime(2026, 12, 22, 1, 30))
    session.add(note)
    session.commit()
    day = datetime(2026, 12, 21).date()
    assert voice.as_notes(session, [note])[0]["created_at"] == "2026-12-21"
    assert voice.written_on(session, day, ["2026-12-21", "2026-12-20"]) == {day: 1}
    assert voice.week_counts(session, day, 7)[0] == 1
    assert [e.id for e in voice.this_day_before(session, datetime(2027, 12, 21).date())] == [note.id]


def test_chat_reads_a_reminder_s_time_on_the_person_s_clock(session, monkeypatch):
    from zoneinfo import ZoneInfo

    from tessellate.api import chat_loaders
    from tessellate.core.database import Reminder

    monkeypatch.setattr(chat_loaders, "loaded_users_clock", lambda at: at.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo("America/New_York")))
    session.add(Reminder(text="Take pills", due_at=datetime(2026, 12, 22, 2, 0)))
    session.commit()
    assert chat_loaders._reminders(session)[0]["due_at"] == datetime(2026, 12, 21, 21, 0)
