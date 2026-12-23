"""L-general-3100: three skills that change things run with no model, as one card with a tick per change."""

import json
from datetime import timedelta

import pytest

from tessellate.ai import skill_acts, skill_composer, tools
from tessellate.core.database import Conversation, EntryLink
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock


@pytest.mark.parametrize("name", ["Pin the chats I return to", "Archive stale notes", "Fix my links"])
def test_the_skill_runs(name):
    assert skill_composer.plan({"name": name, "builtin": True}, {})[0] == "act"


@pytest.mark.parametrize(("span", "days"), [("3 months", 90), ("a year", 365), ("90 days", 90), ("45", 45), ("", 90), ("two weeks", 14)])
def test_the_span_is_read(span, days):
    assert skill_acts.days_in(span) == days


def _run(session, what, inputs=None):
    events = skill_acts.events(session, what, inputs)
    card = next((e for e in events if e["type"] == "act"), None)
    for step in card["steps"] if card else []:
        assert "error" not in tools.execute_tool(session, step["name"], step["arguments"]), step
    return events[0]["delta"], card


def test_only_long_unpinned_chats_are_offered(session):
    for title, turns in (("Boiler", 6), ("Hello", 1)):
        session.add(Conversation(title=title, messages=json.dumps([{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}] * turns)))
    session.commit()
    _, card = _run(session, "pin_chats")
    assert [i.split(" (")[0] for i in card["items"]] == ["Boiler"]


def test_stale_notes_are_archived_and_fresh_ones_left(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    old = manager.create_entry(session, content="Old allotment plan")
    new = manager.create_entry(session, content="Fresh shopping list")
    old.created_at = old.updated_at = SUITE_NOW.replace(tzinfo=None) - timedelta(days=200)
    session.commit()
    _, card = _run(session, "archive_stale", {"span": "3 months"})
    session.refresh(old), session.refresh(new)
    assert len(card["steps"]) == 1 and old.archived_at is not None and new.archived_at is None


def test_a_link_between_unlike_notes_is_taken_out_and_a_like_one_kept(session):
    a, b, c = (manager.create_entry(session, content=t) for t in ("Boiler service booked", "Sourdough starter feeding", "Boiler pressure dropped"))
    session.add(EntryLink(source_entry_id=a.id, target_entry_id=b.id))
    session.add(EntryLink(source_entry_id=a.id, target_entry_id=c.id))
    session.commit()
    _, card = _run(session, "fix_links")
    assert card["steps"][0] == {"name": "unlink_notes", "arguments": {"note_id": a.id, "other_note_id": b.id}}
    left = {(link.source_entry_id, link.target_entry_id) for link in session.query(EntryLink)}
    assert left == {(a.id, c.id)}


def test_nothing_to_do_says_so(session):
    for what in skill_acts.ACTS:
        line, card = _run(session, what)
        assert card is None and line
