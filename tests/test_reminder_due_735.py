"""L-chat-735: a reminder's day is said as "due", never "written on"."""

from __future__ import annotations

from datetime import datetime

from tessellate.core.database import Reminder
from tests._r5_1108 import driver


def test_a_reminder_is_due_not_written(client, session, monkeypatch):
    ask = driver(client, session, monkeypatch)
    session.add(Reminder(text="Submit database assignment 2", due_at=datetime(2026, 11, 23, 10)))
    session.commit()
    said = ask("what's the latest on the assignment")["text"]
    assert "due" in said and "written" not in said, said
