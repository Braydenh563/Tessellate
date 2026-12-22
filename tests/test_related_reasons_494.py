"""L-chat-494: the Also panel ("Elsewhere in your notebook:") says why each
item is there, and a date list or a count list carries no panel."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from tessellate.core.database import Entity, EntityMention, EntryLink, utcnow
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock
from tests.test_composer_foot_1466 import COACH, GYM, _asked



@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """The notes are dated from utcnow(), and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)

def _two(session, *, reason=None, tags=(None, None), written=None):
    gym = manager.create_entry(session, GYM)
    coach = manager.create_entry(session, COACH)
    for entry, tag in zip((gym, coach), tags):
        if tag:
            entry.tags = json.dumps([tag])
    if written:
        gym.created_at = gym.updated_at = written
    session.add(EntryLink(source_entry_id=coach.id, target_entry_id=gym.id, reason=reason))
    session.commit()
    return gym, coach


def _reason(client):
    (event,) = _asked(client, "what is my gym plan")["related"]
    (item,) = event["items"]
    return item["reason"]


def test_the_links_own_reason_is_said(client, session):
    _two(session, reason="**Coach** feedback on the plan.")
    assert _reason(client) == "Coach feedback on the plan"


def test_a_shared_tag_is_the_reason_when_the_link_has_none(client, session):
    _two(session, tags=("fitness", "Fitness"), written=utcnow() - timedelta(days=9))
    assert _reason(client) == "Shares the tag “fitness”"


def test_a_shared_person_is_the_reason(client, session):
    gym, coach = _two(session, written=utcnow() - timedelta(days=9))
    sam = Entity(name="Sam", kind="person")
    session.add(sam)
    session.flush()
    session.add_all([EntityMention(entity_id=sam.id, entry_id=gym.id), EntityMention(entity_id=sam.id, entry_id=coach.id)])
    session.commit()
    assert _reason(client) == "Also names Sam"


def test_the_same_day_is_the_reason(client, session):
    _two(session)
    assert _reason(client) == "Written the same day"


def test_otherwise_it_names_the_note_it_is_linked_to(client, session):
    _two(session, written=utcnow() - timedelta(days=9))
    assert _reason(client).startswith("Linked to “Gym plan")


def test_a_date_list_carries_no_panel(client, session):
    """The audit's case: Gym plan beside "notes from last month"."""
    gym = manager.create_entry(session, GYM)
    old = manager.create_entry(session, "Bought new running shoes for the race")
    #: 15 days before the pinned 1 August is mid July, last month; the old 35 days
    #: read the real clock and fell in June under the pin.
    old.created_at = old.updated_at = utcnow() - timedelta(days=15)
    session.add(EntryLink(source_entry_id=old.id, target_entry_id=gym.id))
    session.commit()
    out = _asked(client, "notes from last month")
    assert "running shoes" in out["text"]
    assert "related" not in out


def test_a_count_shape_carries_no_panel():
    from tessellate.api import chat_related

    assert chat_related.no_panel({"shape": "digest:count"})
    assert chat_related.no_panel({"shape": "recall"})
    assert not chat_related.no_panel({"shape": "digest:fact"})


def test_an_elsewhere_item_says_the_word_it_holds(session):
    from tessellate.api.chat_elsewhere import _related_elsewhere
    from tessellate.core.database import Document

    session.add(Document(title="Passport renewal", content="Forms for the visa office"))
    session.commit()
    (item,) = _related_elsewhere(session, "where is my visa form")
    assert item["reason"] == "Mentions “visa”"


def test_the_panel_says_each_reason_once_above_its_notes():
    from tests._app_js import all_js_text

    js = all_js_text()
    assert 'mutedSpan("answer-related-why", reason)' in js
