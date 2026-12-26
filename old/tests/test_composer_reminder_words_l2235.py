"""L-chat-2235: reminder text relative words resolved twice; 'next week' window (audit-1221 C-15)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Reminder
from tests._clock import pin_clock
from tests.test_parity_acts_1110 import stream

NOW = datetime(2026, 12, 21, 9, 0)  # a Monday


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _remind(session, text, due):
    session.add(Reminder(text=text, due_at=due))
    session.commit()


def test_next_week_is_the_week_after_this_one(client, session):
    _remind(session, "Dentist", datetime(2026, 12, 23, 10))
    _remind(session, "Passport", datetime(2026, 12, 29, 10))
    said = stream(client, "what reminders do I have next week")["text"]
    assert "Passport" in said and "Dentist" not in said, said


@pytest.mark.parametrize("question", ["reminders next week", "my reminders next week", "tasks next week"])
def test_a_kind_word_beside_next_week_is_the_week_not_a_search(client, session, question):
    _remind(session, "Call mum next week", datetime(2026, 12, 24, 10))
    _remind(session, "Passport", datetime(2026, 12, 29, 10))
    said = stream(client, question)["text"]
    assert "Passport" in said and "Call mum" not in said, said
