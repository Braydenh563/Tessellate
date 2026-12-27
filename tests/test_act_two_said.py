"""A second act in one sentence is done, or said plainly as not done. Through POST /chat/stream with no model."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager
from tessellate.repo import reminders  # noqa: F401

from tests.test_engine_routing_1114 import NOW  # noqa: F401
from tests.test_engine_routing_1114 import _fixed_now  # noqa: F401


@pytest.fixture
def seeded(ai_client, fake_ollama, session):
    fake_ollama.running = False
    for title, cat, tag in (("Standup", "Work", "work"), ("Plan", "Work", "work"), ("Wifi", "Home", "home"),
                            ("Seeds", "Garden", "garden"), ("Beds", "Garden", "garden"), ("Curry", "Recipes", "recipe"), ("Soup", "Recipes", "recipe")):
        manager.create_entry(session, f"# {title}\n\nSomething about {title.lower()}.", category_name=cat, tags=[tag])
    session.commit()
    return ai_client


def _said(client, question):
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        assert response.status_code == 200
        events = [json.loads(line) for line in response.iter_lines() if line]
    cards = [e for e in events if e["type"] == "act" and e.get("steps")]
    return cards, " ".join(str(e.get("delta") or e.get("line") or e.get("text") or "") for e in events)


@pytest.mark.parametrize(("question", "second"), [
    ("archive my recipes and delete my work notes", "delete my work notes"),
    ("tag my work notes urgent and archive them", "archive them"),
    ("move my garden notes to Travel and delete the blank one", "delete the blank one"),
    ("delete my work notes except the plan and delete wifi", "delete wifi"),
    ("delete my garden notes and water plants reminder", "water plants reminder"),
])
def test_the_second_act_is_done_or_named(seeded, question, second):
    cards, text = _said(seeded, question)
    assert f"Not done yet: “{second}" in text or f"Not done yet: “delete {second}" in text, (cards, text)
    assert len(cards) <= 1


def test_two_kinds_after_one_verb_ask(seeded):
    cards, text = _said(seeded, "delete my notes and reminders about soup")
    assert not cards, cards
    assert "one at a time" in text, text
