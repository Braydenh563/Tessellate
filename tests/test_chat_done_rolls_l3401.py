"""L-general-3401: chat's Done on a repeating reminder moves it to its next
time, as the app's Done does, and Undo puts the old time back."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import commands, tools
from tessellate.core.database import Reminder
from tests._clock import pin_clock

NOW = datetime(2026, 11, 2, 9, 0)


def test_done_on_a_repeating_reminder_moves_it_and_undo_returns_it(ai_client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    made = tools.execute_tool(session, "set_reminder", {"text": "water the plants", "due_at": "2026-11-02T10:00", "recurring": "daily"})
    row = session.get(Reminder, made["id"])
    was = row.due_at
    out = tools.execute_tool(session, "complete_reminder", {"reminder_id": made["id"]})
    session.expire_all()
    assert row.done is False and row.due_at > was
    assert out["done"] is False and out["due_at"]
    undo = commands._step_undo("complete_reminder", {"reminder_id": made["id"]}, out)
    assert undo["tool"] == "snooze_reminder"
    commands.run(session, [{"name": undo["tool"], "arguments": dict(undo["arguments"])}])
    session.expire_all()
    assert row.due_at == was
