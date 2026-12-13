"""L-chat-336, from the composer audit (2026-12-06): one Monday to Sunday
week; a reminder and a note line for one due thing are one line; a due line
says what is due; Overdue is listed only for today, this week or a plain
"what's due", never under one future day.

Fixed clock: Wednesday 9 December 2026, 9:00.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer_plan, composer_study, recognise_windows

NOW = datetime(2026, 12, 9, 9, 0)
MADE = datetime(2026, 12, 1, 9, 0)
NOTES = [
    {"id": 3, "content": "# Dentist\n\nDentist check-up on Friday 11 December at 3pm.", "created_at": MADE},
    {"id": 4, "content": "# Assignment 2\n\nDue Monday 14 December.", "created_at": MADE},
]
DENTIST = {"text": "Dentist appointment", "due_at": datetime(2026, 12, 11, 15, 0), "done": False}
LATE = {"text": "Pay the phone bill", "due_at": datetime(2026, 12, 2, 9, 0), "done": False}


def _reply(question, reminders=(DENTIST, LATE)):
    ctx = composer_study.Ctx(question=question, notes=list(NOTES), now=NOW, reminders=list(reminders))
    reply = composer_plan.answer(ctx)
    assert reply is not None, question
    return reply.text


def test_one_week_function():
    assert recognise_windows.week_bounds(date(2026, 12, 9)) == (date(2026, 12, 7), date(2026, 12, 13))
    assert recognise_windows.week_bounds(date(2026, 12, 13), -1) == (date(2026, 11, 30), date(2026, 12, 6))


def test_a_reminder_and_its_note_are_one_line():
    said = _reply("what's due this week")
    lines = [line for line in said.splitlines() if "entist" in line]
    assert len(lines) == 1, said
    assert "reminder" in lines[0] and "#/notes/3" in lines[0], lines


def test_a_due_line_says_what_is_due():
    said = _reply("what's due in the next 7 days")
    line = next(line for line in said.splitlines() if "#/notes/4" in line)
    #: The note's name opens the line as its subject; the link stays beside it (audit 1030 Z43 keeps both).
    assert line.startswith("- Assignment 2 due Monday 14 December."), said


@pytest.mark.parametrize("question", ["what's due this week", "what's due today", "what's due"])
def test_overdue_is_on_today_this_week_and_due(question):
    assert "Overdue" in _reply(question) and "phone bill" in _reply(question), question


@pytest.mark.parametrize("question", ["what's on Friday", "what's due on Friday 11 December", "what's due next week"])
def test_overdue_is_not_on_a_day_ahead(question):
    said = _reply(question)
    assert "Overdue" not in said and "phone bill" not in said, said


def test_a_day_ahead_with_only_overdue_is_said_as_nothing_due():
    said = _reply("what's due on Thursday 10 December", reminders=(LATE,))
    assert "phone bill" not in said and "Overdue" not in said, said
