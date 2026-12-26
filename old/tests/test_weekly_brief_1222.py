"""'Weekly brief' is this week's review, never the nearest old note (owner, 2026-12-22).

In Chat with the model off, "weekly brief" answered "Most recently, on 21 September: You needed to
finish your IT assignment": the review's words knew review, recap and digest but not brief, so the
ask fell to a note search. Fixed clock; asked through the chat route, Agent on and off."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import briefing, review_words
from tessellate.core.database import Reminder
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 10, 33)
OLD = "# Current Commitments\n\nWeekly brief: finish the IT assignment, due on Friday 25 September."

WEEK = [
    "weekly brief", "Weekly briefing", "my weekly brief", "weekly brief please", "give me my weekly brief",
    "brief me on my week", "brief me on this week", "this week's brief", "week brief", "weekly update",
    "weekly overview", "weekly rundown", "weekly report", "weekly wrap-up", "weekly catch up",
    "weekly review please", "brief for the week", "summary of this week", "weekly review", "how was my week",
]
DAY = ["daily brief", "my daily brief", "morning brief", "morning brief please", "brief me on today", "brief me on my day", "daily briefing"]
NEITHER = [
    "weekly brief for the design team", "write a weekly brief for my boss", "weekly report template",
    "weekly update meeting", "weekly shopping", "brief me on biology", "brief", "weekly", "the brief for the logo",
]


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _note(session, text, made):
    entry = manager.create_entry(session, text, category_name="Study")
    entry.created_at = entry.updated_at = made
    session.commit()
    return entry


def _answer(client, question, use_tools=False):
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": use_tools, "history": []}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.mark.parametrize("said", WEEK)
def test_these_words_ask_for_the_week(said):
    assert review_words.kind(said) == "week"
    assert briefing.asked(said) is False


@pytest.mark.parametrize("said", DAY)
def test_these_words_ask_for_the_days_briefing(said):
    assert briefing.asked(said) is True


@pytest.mark.parametrize("said", NEITHER)
def test_a_brief_about_something_else_is_neither(said):
    assert review_words.kind(said) is None
    assert briefing.asked(said) is False


@pytest.mark.parametrize("use_tools", [False, True])
@pytest.mark.parametrize("said", ["weekly brief", "brief me on my week", "weekly update"])
def test_a_weekly_brief_reads_this_week_and_not_an_old_note(client, session, said, use_tools):
    _note(session, OLD, datetime(2026, 9, 21, 9, 0))
    _note(session, "# Bike service\n\nThe rear brake needs a new cable.", datetime(2026, 12, 21, 9, 0))
    session.add(Reminder(text="Pay rent", due_at=datetime(2026, 12, 23, 17, 0)))
    session.commit()
    text = _answer(client, said, use_tools)
    assert "Bike service" in text and "Pay rent" in text, text
    assert "Most recently" not in text and "September" not in text and "Commitments" not in text, text


@pytest.mark.parametrize("use_tools", [False, True])
def test_a_week_with_nothing_in_it_says_so(client, session, use_tools):
    _note(session, OLD, datetime(2026, 9, 21, 9, 0))
    text = _answer(client, "weekly brief", use_tools)
    assert "this week" in text and "September" not in text and "Commitments" not in text, text


@pytest.mark.parametrize("use_tools", [False, True])
def test_a_daily_brief_is_the_days_briefing(client, session, use_tools):
    _note(session, OLD, datetime(2026, 9, 21, 9, 0))
    text = _answer(client, "daily brief", use_tools)
    assert "Here is Tuesday 22 December" in text and "September" not in text, text
