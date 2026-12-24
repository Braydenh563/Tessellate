"""Owner, 2026-12-21: "what did I shoot in that golf game I mentioned" quoted a note
written Wednesday 4 November that says "on Monday" with no day; the Mentions chip
already said 2 Nov. Fixed clock: Monday 21 December 2026, 09:00."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests.test_composer_route_688 import _ask
from tests._clock import pin_clock

NOW = datetime(2026, 12, 21, 9, 0)
GOLF = "You played a game of golf for 18 holes at Windaroo on Monday which was fun but the greens were kinda ass and really dry, you shot like 130"
QUESTION = "what did I shoot in that golf game I mentioned"


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.fixture
def golf(session):
    entry = manager.create_entry(session, GOLF)
    entry.created_at = entry.updated_at = datetime(2026, 11, 4, 10, 0)
    session.commit()
    manager.record_dates(session, entry, now=entry.created_at)
    session.commit()


def test_a_bare_weekday_in_a_quoted_note_says_its_day(client, golf):
    said = _ask(client, QUESTION, history=[])["text"]
    assert "on Monday 2 November which was fun" in said, said


def test_a_past_day_offers_no_reminder_or_week_chip(client, golf):
    events = _ask(client, QUESTION, history=[])
    assert events["frame"][0]["frame"]["dates"] == ["2026-11-02"]
    nxt = events["grounding"][0]["next"]
    assert not any(c.startswith("Remind me") or c == "What else is on that week?" for c in nxt), nxt
