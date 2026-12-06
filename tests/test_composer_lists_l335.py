"""L-chat-335, from the composer audit (2026-12-06): a list the composer cuts
says how many it left out ("And 3 more."), and every time it says goes
through the one clock formatter (`clock_words.clock_time`, the time format
setting). Before, the Overdue list stopped at five, the plan at four, the
"what's left" reminders at the cap and the reminders on a subject at ten,
each with no word of the rest.

Fixed clock: Wednesday 9 December 2026, 9:00.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import clock_words, composer_plan, composer_study, realise

NOW = datetime(2026, 12, 9, 9, 0)
LATE = [{"text": f"Late chore {n}", "due_at": datetime(2026, 12, 1, 9, 0) + timedelta(hours=n), "done": False} for n in range(8)]


def _reply(question, reminders):
    ctx = composer_study.Ctx(question=question, notes=[], now=NOW, reminders=list(reminders))
    reply = composer_plan.answer(ctx)
    assert reply is not None, question
    return reply.text


def test_a_cut_list_says_how_many_more():
    assert realise.capped(["a", "b", "c"], 2) == ["a", "b", "", "And 1 more."]
    assert realise.capped(["a", "b"], 2) == ["a", "b"]


@pytest.mark.parametrize("question", ["what's due this week", "what's due today"])
def test_the_overdue_list_says_the_rest(question):
    said = _reply(question, LATE)
    shown = [line for line in said.splitlines() if "Late chore" in line]
    assert len(shown) < 8 and f"And {8 - len(shown)} more." in said, said


def test_the_days_plan_says_the_rest_of_overdue():
    said = _reply("what's my plan for today", LATE)
    shown = [line for line in said.splitlines() if "Late chore" in line]
    assert shown and (len(shown) == 8 or f"And {8 - len(shown)} more." in said), said


def test_the_open_reminders_say_the_rest():
    many = [{"text": f"Chore {n}", "due_at": datetime(2026, 12, 20, 9, 0) + timedelta(hours=n), "done": False} for n in range(composer_plan.MAX_ITEMS + 3)]
    said = _reply("what's left to do", many)
    shown = [line for line in said.splitlines() if "Chore " in line]
    assert len(shown) == composer_plan.MAX_ITEMS and "And 3 more." in said, said


def test_one_clock_formatter_follows_the_setting(monkeypatch):
    at = datetime(2026, 12, 9, 19, 0)
    assert clock_words.clock_time(at) == "7pm"
    monkeypatch.setitem(clock_words._TIME_FORMAT, "setting", "24")
    assert clock_words.clock_time(at) == "19:00"


def _month_first(monkeypatch):
    from tessellate.ai import recognise

    monkeypatch.setattr(recognise, "_reads_month_first", lambda _hint: True)


def test_one_day_formatter_with_the_year_only_when_it_differs():
    today = NOW.date()
    assert realise.say_day(today) == "Wednesday 9 December"
    assert realise.say_day(today, short=True) == "Wed 9 Dec"
    assert realise.say_day(today.replace(year=2027), today) == "Thursday 9 December 2027"
    assert realise.say_day(today, today, weekday=False) == "9 December"


def test_the_day_formatter_follows_the_date_order(monkeypatch):
    _month_first(monkeypatch)
    assert realise.say_day(NOW.date()) == "Wednesday December 9"


def test_a_reminder_day_follows_the_date_order(monkeypatch):
    from tessellate.ai import composer_reminders

    _month_first(monkeypatch)
    #: Before, the reminders answer built its own "Friday 18 December" and never read the setting.
    assert composer_reminders._day_said(datetime(2026, 12, 18, 19, 0), NOW.date()) == "Friday December 18 at 7pm"


def test_goal_and_chip_days_follow_the_date_order(monkeypatch):
    from tessellate.ai import composer_goals

    _month_first(monkeypatch)
    today = NOW.date()
    assert composer_goals._when("2026-12-31", today) == ", by December 31"
    assert composer_goals._when("2027-01-05", today) == ", by January 5, 2027"
