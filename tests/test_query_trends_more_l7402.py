"""Trends of one subject, habits, what is long untouched, and the short follow-ons (L-chat-7402, the blind test of
2026-12-27). Clock: Wednesday 23 December 2026, 10:00."""

from __future__ import annotations


from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.core.database import Contact, Entry, Goal, GoalItem
from tests._chat_acts import ask
from tests.test_query_trends_l7402 import _fixed_now, note, said  # noqa: F401  # fixture


@pytest.fixture()
def logs(session):
    """Reading weekly to last week, running weekly until October, one lone trip."""
    for n in range(8):
        note(session, f"Reading log {n + 1}", 20 + 10 * n, *[(2026, 10 + (28 + 7 * n - 1) // 30, (28 + 7 * n - 1) % 30 + 1)] if n < 1 else [(2026, 11 if n < 5 else 12, (n if n < 5 else n - 4) * 6)])
    for n in range(6):
        note(session, f"Running log {n + 1}", 15, (2026, 8 if n < 3 else 9, 7 * (n % 3 + 1)))
    note(session, "Trip to Kyoto", 40, (2026, 2, 3))
    for entry in session.scalars(select(Entry)):
        entry.edited_at = None  # tagging them for the test is no edit of a person's
    session.commit()


def follow(client, first, then):
    line, card = ask(client, then, [{"question": first, "answer": "Here."}])
    assert card is None, card
    return line


def test_a_subject_is_counted_and_not_judged(client, logs):
    line = said(client, "is my running getting better")
    assert "not judge" in line and "Running log 6" in line and "August" in line
    assert "Yes" not in line.split("\n")[0]
    line = said(client, "is my reading growing over time")
    assert line.startswith("Your notes about reading: yes.") and "| November 2026 | 4 |" in line, line
    line = said(client, "how has my reading changed over the year")
    assert "Your notes about reading: more." in line, line


def test_a_subject_with_no_notes_is_not_answered_as_a_trend(client, logs):
    assert "Your notes about" not in said(client, "is my sister getting better")


def test_which_log_is_kept_and_which_has_stopped(client, logs):
    line = said(client, "which log am i keeping up with best")
    assert line.startswith("**Reading log** is the one you keep up with best"), line
    assert "every 6 days" in line or "every 7 days" in line
    line = said(client, "is there anything ive stopped doing")
    assert "**Running log**: 6 so far, usually every 7 days, last 93 days ago" in line and "Reading" not in line, line


@pytest.mark.parametrize("asked", ["what hasnt been touched in ages", "tell me something i forgot about", "what have i forgotten about"])
def test_what_is_long_untouched_leads_with_the_oldest(client, logs, asked):
    line = said(client, asked)
    assert "\n- [Trip to Kyoto](" in line and line.index("Trip to Kyoto") < line.index("Running log 1"), line


def test_the_short_follow_ons(client, session, logs):
    for title, done in (("Learn piano", 1), ("Paint the hall", 3)):
        goal = Goal(title=title)
        session.add(goal)
        session.flush()
        session.add_all([GoalItem(goal_id=goal.id, text=f"step {n}", done_at=datetime(2026, 12, 1) if n < done else None) for n in range(4)])
    session.commit()
    line = follow(client, "which goal is furthest along", "and the one furthest behind?")
    assert line.startswith("[Learn piano]") and "furthest behind" in line, line
    line = follow(client, "am i writing more or less each month", "what about reading stuff")
    assert "about reading" in line and "| November 2026 | 4 |" in line, line
    line = follow(client, "what are my longest notes", "and the short ones?")
    assert "Running log" in line and "Reading log 8" not in line, line


def test_who_is_known_best_is_who_has_the_most_details(client, session):
    session.add_all([Contact(name="Anna Reed", description="", birthday="1990-04-02", details='[{"kind": "phone", "value": "0400 000 001"}]'), Contact(name="Tom Fox", description="")])
    session.commit()
    assert said(client, "who do i know best").startswith("[Anna Reed]")


def test_who_is_mentioned_most_with_nobody_read_yet(client, logs):
    assert "No person is named" in said(client, "whos mentioned the most")


def test_what_i_stopped_writing_about_is_a_question_of_subjects():
    from tessellate.ai import query_trends_more

    assert not query_trends_more.asks("what have I stopped writing about")
    assert query_trends_more.asks("what have I stopped doing lately")


def test_what_i_stopped_writing_about_names_the_quiet_subject(client, session):
    from tests.test_query_trends_l7402 import note

    for n in range(4):
        note(session, f"Seed swap {n}", 12, (2026, 5 + n, 3), tags=["garden"])
        note(session, f"Standup {n}", 12, (2026, 12, 10 + n), tags=["work"])
    line, card = ask(client, "what have I stopped writing about")
    assert card is None and "garden" in line and "log or habit" not in line, line
