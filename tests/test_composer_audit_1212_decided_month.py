"""Composer audit 2026-12-12 row 16, the rest (LEDGER L-chat-485).

"what did I decide about the reporting service" answered "You decided to use
MongoDB" because the search wanted every word of "decide about the reporting
service" and found only the older "Database choice" note; the note that
reverses it ("Changed my mind: we use Postgres") never reached the composer's
supersede. "summarise this month" ended on a log of reminders set ("set the
reminder Send Dana the plan; set the reminder ...") and said nothing the month
held. Each answer is read in its assertion. Fixed clock."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed, seed_reminders
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def book(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return client


def test_a_decision_question_reads_the_newer_note_that_reverses_it(book):
    said = _chat(book, "what did I decide about the reporting service")["text"]
    assert said.startswith("You changed your mind: you use Postgres, not MongoDB, for the reporting service."), said
    assert "You decided to use MongoDB" not in said, said


@pytest.fixture
def month(book, session):
    from tessellate.core.database import Reminder

    seed_reminders(session)
    session.add(Reminder(text="Pay the deposit", due_at=datetime(2026, 12, 4, 9), done=True,
                         done_at=datetime(2026, 12, 4, 10), created_at=datetime(2026, 11, 20, 10)))
    session.commit()
    return book


def test_this_month_says_what_it_held_before_its_counts(month):
    said = _chat(month, "summarise this month")["text"]
    assert said.startswith(
        "This month: Dana asked for a plan by 20 December and you decided to hire a contractor for testing ([1:1 with Dana](#/notes/32)); "
        "you slept 5 hours and felt awful all day ([“Slept 5 hours, felt awful all…”](#/notes/12)); "
        "launch moves to 15 January and export moves to January ([Project sync](#/notes/17)); "
        "Raj is blocked on the API keys and Dana wants the Q4 report draft by Wednesday ([Standup notes](#/notes/8)). You ticked off Pay the deposit."
    ), said
    assert said.index("This month:") < said.index("This month (1 to 12 December) you made"), said


def test_reminders_set_are_a_count_not_a_log(month):
    said = _chat(month, "summarise this month")["text"]
    assert "set the reminder" not in said, said
    assert "ticked off the reminder" not in said, said
    assert "- **Also changed:** set seven reminders." in said, said
