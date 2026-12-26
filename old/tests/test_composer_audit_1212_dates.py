"""Composer audit 2026-12-12, the date rows: a day and month with no year (L-chat-472) and a bare weekday (L-chat-473).

Each test runs the composer's own readers on notes written on a fixed day and asked about on a fixed today."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer, composer_plan, composer_versus

TODAY = date(2026, 12, 12)

_EXAMS = {"id": 19, "content": "Exam timetable\n\n- Cloud computing: 24 November, 9am, Hall B\n- Marketing: 26 November, 2pm, Hall A\n- Accounting: 1 December, 9am, Hall B", "created_at": "2026-11-02T13:50:00"}
_MUM = {"id": 5, "content": "# Mum birthday\n\nMum turns 60 on 3 December.", "created_at": "2025-09-06T10:00:00"}


def _view(note: dict):  # noqa: ANN202
    return composer.read_note(note, 0)


def test_an_old_timetable_is_not_next_years():
    """"what exams are coming up" said "24 November 2027 to 1 December 2027"
    for a timetable written on 2 November 2026: the exams were last month."""
    assert composer_versus.dates_of(_view(_EXAMS), TODAY) == []


def test_a_birthday_still_comes_round():
    """Only a yearly day rolls forward: Mum's 3 December is next year's."""
    days = [d for d, _said, _at in composer_versus.dates_of(_view(_MUM), TODAY)]
    assert days == [date(2027, 12, 3)]


def test_a_due_day_gone_is_the_nearer_one():
    """"what is due on 14 November" asked on 12 December is this 14 November
    (a Saturday), not "Sunday 14 November" 2027."""
    win = composer_plan.window("what is due on 14 November", TODAY)
    assert win is not None and win[0] == win[1] == date(2026, 11, 14)
    assert composer_plan._asks_due("what is due on 14 November", TODAY)


def test_a_future_word_still_looks_ahead():
    """"what will be due on 14 November" says the future: next year's."""
    win = composer_plan.window("what will be due on 14 November", TODAY)
    assert win is not None and win[0] == date(2027, 11, 14)


_UNI = {"id": 14, "content": "my uni days this week are Tuesday and Thursday", "created_at": "2026-07-17T09:00:00"}
_GYM = {"id": 22, "content": "Gym plan\n\nMonday push, Wednesday pull, Friday legs.", "created_at": "2026-08-01T09:00:00"}
_DUE = {"id": 11, "content": "Cloud assignment 2\n\nDeploy a three tier web app on AWS. Due 14 November. Worth 30%.", "created_at": "2026-09-23T12:58:00"}


def _plan(question: str, notes: list[dict]):  # noqa: ANN202
    from datetime import datetime

    from tessellate.ai import composer_study

    return composer_plan.answer(composer_study.Ctx(question=question, notes=notes, now=datetime(2026, 12, 12, 10), reminders=[]))


def test_a_week_said_in_a_note_is_not_every_week():
    """"what is on 15 December" listed "my uni days this week are Tuesday and
    Thursday", written 17 July: that week, not every Tuesday (L-chat-473)."""
    reply = _plan("what is on 15 December", [_UNI, _GYM])
    assert reply is None or "uni days" not in reply.text


def test_a_habit_on_its_day_offers_no_reminder_chip():
    """"what's on 18 December" offered "Remind me about Gym plan on 18 December"
    for a weekly gym plan: a habit is on its day, but no day to be reminded of.
    The head keeps "dated item" (test_composer_w8b_1111 holds that wording)."""
    reply = _plan("what's on 18 December", [_GYM])
    assert reply is not None and "Friday legs" in reply.text, reply
    assert not any(a.startswith("Remind me") for a in reply.asks), reply


def test_a_due_day_gone_lists_what_was_due():
    """"what is due on 14 November" asked on 12 December finds the note that says "Due 14 November"."""
    reply = _plan("what is due on 14 November", [_DUE])
    assert reply is not None and "Saturday 14 November" in reply.text and "Cloud assignment 2" in reply.text, reply
