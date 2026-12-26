"""'Brief me' in Chat writes the briefing on request (L-chat-870); the answer is a turn of the
chat, so it is stored with the conversation like the scheduled one (L-chat-871). No model."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import briefing
from tessellate.core.database import Reminder
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 11, 10, 9, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _answer(client, question):
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.mark.parametrize("said", ["brief me", "Give me a briefing", "my daily briefing please", "can you brief me"])
def test_a_bare_briefing_request_is_answered_from_reminders_and_changes(client, session, said):
    manager.create_entry(session, "# Tram pass\n\nRenew it.", category_name="Work")
    session.add(Reminder(text="Pay rent", due_at=datetime(2026, 11, 10, 17, 0)))
    session.add(Reminder(text="Old thing", due_at=datetime(2026, 11, 8, 17, 0)))
    session.commit()
    text = _answer(client, said)
    assert "Here is Tuesday 10 November" in text
    assert "Pay rent (17:00)" in text and "Old thing" in text and "Tram pass" in text
    assert "own tools" not in text and "last briefing" not in text


@pytest.mark.parametrize("said", ["brief me on the tram pass", "briefing notes for monday", "what is a briefing"])
def test_a_briefing_about_a_subject_is_not_the_morning_briefing(said):
    assert briefing.asked(said) is False
    assert briefing.asked("brief me") is True
