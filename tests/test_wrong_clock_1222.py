"""A computer whose clock is wrong for one start loses nothing.

A flat clock battery starts a computer years out, and the network puts it
right a minute later. The bin, a note's older versions and old chats all go by
age, so one start in 2037 emptied the bin for good.
"""

from __future__ import annotations

import importlib
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from tessellate.api import app as app_module
from tessellate.core import deps
from tessellate.core.database import AuditLog, Entry
from tests._clock import pin_clock

DAY = datetime(2026, 6, 3, 10, 0, tzinfo=timezone.utc)


@pytest.fixture
def clock(monkeypatch):
    now = {"at": DAY}
    pin_clock(monkeypatch, lambda: now["at"])
    return now


def _binned(client) -> int:
    made = client.post("/entries", json={"content": "the only copy of the recipe"})
    note = made.json()["id"]
    client.delete(f"/entries/{note}")
    return note


def _in_bin(note: int) -> bool:
    with deps.get_db().session() as session:
        return session.scalar(select(Entry.id).where(Entry.id == note).execution_options(include_deleted=True)) is not None


def test_a_start_years_ahead_leaves_the_bin_and_the_history(client, clock):
    note = _binned(client)
    clock["at"] = DAY + timedelta(days=4000)
    app_module._purge_expired_bin_entries()
    app_module._compact_event_log()
    assert _in_bin(note)
    with deps.get_db().session() as session:
        kept = session.scalars(select(AuditLog.payload).where(AuditLog.entity_id == note)).all()
    assert any(kept)


def test_an_ordinary_month_still_clears_it(client, clock):
    note = _binned(client)
    clock["at"] = DAY + timedelta(days=30)
    client.post("/entries", json={"content": "written the day before"})
    clock["at"] = DAY + timedelta(days=31)
    app_module._purge_expired_bin_entries()
    assert not _in_bin(note)


def test_back_from_a_long_time_away_it_clears_on_the_second_day(client, clock):
    note = _binned(client)
    clock["at"] = DAY + timedelta(days=90)
    app_module._purge_expired_bin_entries()
    assert _in_bin(note)
    client.post("/entries", json={"content": "back again"})
    clock["at"] = DAY + timedelta(days=91)
    app_module._purge_expired_bin_entries()
    assert not _in_bin(note)


@pytest.mark.parametrize("due, ticked, following", [
    # 9:00 in London the day before the clocks go forward (UTC+0), then 9:00 the day after (UTC+1), and back again.
    (datetime(2026, 3, 28, 9, 0), datetime(2026, 3, 28, 9, 5), datetime(2026, 3, 29, 8, 0)),
    (datetime(2026, 10, 24, 8, 0), datetime(2026, 10, 24, 8, 5), datetime(2026, 10, 25, 9, 0)),
])
def test_a_daily_reminder_keeps_its_hour_when_the_clocks_change(client, clock, due, ticked, following):
    clock["at"] = ticked.replace(tzinfo=timezone.utc) - timedelta(days=1)
    client.put("/preferences", json={"timezone": "Europe/London"})
    made = client.post("/reminders", json={"text": "Take the tablets", "due_at": due.isoformat() + "Z", "recurring": "daily"})
    clock["at"] = ticked.replace(tzinfo=timezone.utc)
    offset = 0 if due.month == 3 else 60
    after = client.post(f"/reminders/{made.json()['id']}/complete?tz_offset_minutes={offset}")
    assert after.json()["due_at"].startswith(following.isoformat())


def test_a_clock_is_pinned_while_another_thread_is_still_importing(monkeypatch):
    """`soak_server.py` pins a running app: a module half imported has no clock to replace yet."""
    module = importlib.import_module("tessellate.ai.composer")
    monkeypatch.delattr(module, "user_now")
    with pytest.raises(AttributeError):  # whole and without it: the list of holders is wrong, and that is said
        pin_clock(monkeypatch, DAY)
    monkeypatch.setattr(module.__spec__, "_initializing", True, raising=False)
    pin_clock(monkeypatch, DAY)
    assert not hasattr(module, "user_now")
