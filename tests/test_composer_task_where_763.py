"""L-chat-763: a task with no list and no day is asked where it goes, not when; a reminder is still asked when."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns


def _said(client, session, monkeypatch, *said):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return turns(client, *said)[-1]["text"]


def test_a_task_is_asked_where(client, session, monkeypatch):
    got = _said(client, session, monkeypatch, "add a task: buy golf tees")
    assert got.startswith("Where should “buy golf tees” go: onto a list"), got
    assert "What time" not in got


def test_the_line_offered_is_one_that_works(client, session, monkeypatch):
    got = _said(client, session, monkeypatch, "add a task: buy golf tees", "remind me tomorrow at 9 to buy golf tees")
    assert "tomorrow at 9am: buy golf tees" in got, got


def test_a_reminder_is_still_asked_when(client, session, monkeypatch):
    got = _said(client, session, monkeypatch, "remind me to buy golf tees")
    assert "buy golf tees" in got and got.endswith("?") and "go:" not in got, got
