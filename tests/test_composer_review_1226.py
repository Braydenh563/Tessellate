"""Review of the one reader (L-chat-3660): questions a table must leave alone, and the day a named thing is asked for."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import query_answer
from tessellate.core.database import Entry, Goal, GoalItem, Reminder, utcnow

NOW = datetime(2026, 12, 26, 12, 0)


@pytest.fixture
def book(session):
    goal = Goal(title="Run a half marathon")
    session.add_all([goal, Reminder(text="Call the dentist", due_at=utcnow() + timedelta(days=3))])
    session.flush()
    session.add(GoalItem(goal_id=goal.id, text="first step"))
    session.commit()
    return session


@pytest.mark.parametrize("asked", ["how far did i run?", "how far can i run", "how long is a marathon", "when did i run"])
def test_a_question_about_doing_is_not_the_goal_that_shares_a_word(book, asked):
    assert query_answer.answer(asked, book, NOW) is None


def test_how_far_along_still_says_the_goals_steps(book):
    assert "0 of 1 step" in query_answer.answer("how far along is the marathon", book, NOW).plain


def test_when_was_the_dentist_is_the_day_it_is_due_and_not_the_day_it_was_made(book):
    said = query_answer.answer("when was the dentist", book, NOW)
    assert said.plan.tells == ("due_at",)


def test_a_repeating_reminder_due_tomorrow_is_told_on_tomorrow(session):
    session.add(Reminder(text="Take vitamins", due_at=datetime(2026, 12, 16, 10, 0), recurring="daily"))
    session.commit()
    said = query_answer.answer("what reminders do I have tomorrow", session, NOW)
    assert "16 December" not in said.plain and "tomorrow" in said.plain


@pytest.mark.parametrize("asked", [
    "how do reminders work", "what does pinned do", "what does the bin do", "how long can a note be",
    "how many spaces can i have", "can a note be shared", "how long?", "and for how long",
])
def test_how_the_app_behaves_and_a_bare_how_long_are_no_questions_for_the_tables(book, asked):
    assert query_answer.answer(asked, book, NOW) is None


@pytest.mark.parametrize("asked", ["which tag is biggest", "which category is biggest"])
def test_a_figure_of_the_notebook_is_not_the_apps_help(session, asked):
    from tessellate.ai import question_source

    session.add(Entry(content="# Loaf\n\nflour", tags='["baking"]', created_at=NOW))
    session.commit()
    assert question_source.choose(session, asked).used == question_source.NOTES
