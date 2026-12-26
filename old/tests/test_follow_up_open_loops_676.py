"""L-chat-676: "do I need to follow up on anything?" is the open-loops ask, not a word match on a note about
follow-up questions (owner 2026-12-16, INBOX 1920 f)."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core.database import Reminder
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 20, 9, 0)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.mark.parametrize("question", [
    "do I need to follow up on anything?", "anything I need to follow up on", "is there anything to follow up on",
])
def test_follow_up_is_the_open_loops_ask(client, session, question):
    manager.create_entry(session, "# Conversation tips\n\nGood follow-up questions keep a chat going. Ask about their week.")
    session.add(Reminder(text="call the landlord", due_at=datetime(2026, 12, 18, 9)))
    session.commit()
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    assert "landlord" in said, said
    assert "follow-up questions" not in said, said
