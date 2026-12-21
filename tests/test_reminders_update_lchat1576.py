"""L-chat-1576: "update on my reminders" reads the reminders instead of searching the notes for the word. Fixed clock."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core import clock
from tests._clock import pin_clock
from tests.test_show_me_something_lchat1649 import _ask

NOW = datetime(2026, 12, 20, 12, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.mark.parametrize("said", ["update on my reminders", "any updates on my reminders", "status of my reminders"])
def test_an_update_ask_lists_the_reminders(client, said):
    client.post("/reminders", json={"text": "Call the plumber", "due_at": "2026-12-22T09:00:00"})
    answer = _ask(client, said)
    assert "Call the plumber" in answer and "nothing in your notes" not in answer.lower()
