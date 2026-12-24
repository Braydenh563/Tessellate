"""L-general-749: the scheduled briefing is written once when due. The clock
is always a parameter (Wednesday 21 October 2026), never the real one."""

from __future__ import annotations

import datetime as dt
import json
import threading

from sqlalchemy import select

from tessellate.ai import briefing
from tessellate.core.database import Conversation, Reminder
from tessellate.entry import manager

WED = dt.datetime(2026, 10, 21, 9, 0)


def _set(config, frequency="daily", at="08:00", last=""):
    config.set_preference("briefing_frequency", frequency)
    config.set_preference("briefing_time", at)
    config.set_preference("briefing_last_slot", last)


def _count(session) -> int:
    session.expire_all()
    return len(session.scalars(select(Conversation).where(Conversation.title.like("Briefing%"))).all())


def test_due_slot_is_the_newest_slot_only():
    at = dt.time(8, 0)
    assert briefing.due_slot(WED, "off", at, "") is None
    assert briefing.due_slot(dt.datetime(2026, 10, 21, 7, 59), "daily", at, "2026-10-21T08:00") is None
    # a slot missed for five days is one slot, not five
    slot = briefing.due_slot(WED, "daily", at, "2026-10-16T08:00")
    assert slot == dt.datetime(2026, 10, 21, 8, 0)
    assert briefing.due_slot(WED, "daily", at, "2026-10-21T08:00") is None


def test_weekdays_skip_the_weekend_and_weekly_is_monday():
    at = dt.time(8, 0)
    sunday = dt.datetime(2026, 10, 25, 12, 0)
    assert briefing.due_slot(sunday, "weekdays", at, "2026-10-23T08:00") is None  # Friday's is done
    assert briefing.due_slot(sunday, "weekdays", at, "2026-10-22T08:00") == dt.datetime(2026, 10, 23, 8, 0)
    assert briefing.due_slot(sunday, "weekly", at, "2026-10-12T08:00") == dt.datetime(2026, 10, 19, 8, 0)
    assert briefing.due_slot(sunday, "weekly", at, "2026-10-19T08:00") is None


def test_the_first_look_arms_and_writes_nothing(client, session):
    from tessellate.core import deps

    config = deps.get_config()
    _set(config)
    assert briefing.write_if_due(WED, config) is False
    assert config.get_preference("briefing_last_slot") == "2026-10-21T08:00"
    assert _count(session) == 0


def test_written_once_then_not_on_a_second_tick_or_a_restart(client, session):
    from tessellate.core import deps

    config = deps.get_config()
    manager.create_entry(session, "Plan the tram pass")
    session.add(Reminder(text="Pay rent", due_at=dt.datetime(2026, 10, 21, 17, 0)))
    session.add(Reminder(text="Old thing", due_at=dt.datetime(2026, 10, 19, 17, 0)))
    session.commit()
    _set(config, last="2026-10-16T08:00")  # the app was closed for five slots
    assert briefing.write_if_due(WED, config) is True
    assert briefing.write_if_due(WED + dt.timedelta(minutes=1), config) is False  # next tick
    assert briefing.write_if_due(WED + dt.timedelta(hours=3), config) is False  # a restart later the same day
    assert _count(session) == 1
    chat = session.scalars(select(Conversation).where(Conversation.title.like("Briefing%"))).one()
    body = json.loads(chat.messages)[0]["content"]
    assert chat.title == "Briefing, Wednesday 21 October"
    assert "Pay rent (17:00)" in body and "Old thing" in body and "Plan the tram pass" in body
    # the next day's slot is a new one
    assert briefing.write_if_due(WED + dt.timedelta(days=1), config) is True
    assert _count(session) == 2


def test_a_private_note_and_a_draft_are_never_named(client, session):
    """The briefing is a plain chat: a private note's name in it would be the note's words outside the vault."""
    from tessellate.core import deps
    from tessellate.core.database import Entry

    config = deps.get_config()
    manager.create_entry(session, "Plan the tram pass")
    secret = manager.create_entry(session, "Zanzibar passcode ledger")
    draft = manager.create_entry(session, "Halfwritten quokka thought")
    session.get(Entry, secret.id).is_private = True
    session.get(Entry, draft.id).is_draft = True
    session.commit()
    _set(config, last="2026-10-16T08:00")
    assert briefing.write_if_due(WED, config) is True
    chat = session.scalars(select(Conversation).where(Conversation.title.like("Briefing%"))).one()
    body = json.loads(chat.messages)[0]["content"]
    assert "Plan the tram pass" in body and "Zanzibar" not in body and "quokka" not in body
    assert "changed since the last briefing:** 1" in body


def test_a_failed_write_gives_the_claim_back(client, session, monkeypatch):
    from tessellate.core import deps

    config = deps.get_config()
    _set(config, last="2026-10-20T08:00")

    def boom(*_a, **_k):
        raise RuntimeError("locked")

    monkeypatch.setattr(briefing, "compose", boom)
    assert briefing.write_if_due(WED, config) is False
    assert config.get_preference("briefing_last_slot") == "2026-10-20T08:00"
    monkeypatch.undo()
    assert briefing.write_if_due(WED, config) is True


def test_the_setting_saves_validates_and_arms(client):
    got = client.put("/preferences", json={"briefing_frequency": "weekdays", "briefing_time": "07:30"})
    assert got.status_code == 200, got.text
    prefs = client.get("/preferences").json()
    assert (prefs["briefing_frequency"], prefs["briefing_time"]) == ("weekdays", "07:30")
    late = client.put("/preferences", json={"briefing_time": "25:00"})
    often = client.put("/preferences", json={"briefing_frequency": "hourly"})
    assert (late.status_code, often.status_code) == (422, 422)
    client.put("/preferences", json={"briefing_frequency": "off"})
    from tessellate.core import jobs

    # Asked to stop, it returns once the look at the clock it may be in the middle of is over.
    for running in [t for t in threading.enumerate() if t.name == "briefing"]:
        running.join(timeout=10)
    assert "briefing" not in [t["name"] for t in jobs.threads()]
