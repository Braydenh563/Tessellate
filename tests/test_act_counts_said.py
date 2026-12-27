"""A number said in an act ("one of my work notes", "2 recipe notes") is that many notes, or it asks which.
Through POST /chat/stream with no model."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager

from tests.test_engine_routing_1114 import NOW  # noqa: F401
from tests.test_engine_routing_1114 import _fixed_now  # noqa: F401


@pytest.fixture
def seeded(ai_client, fake_ollama, session):
    fake_ollama.running = False
    for i, word in enumerate(("Standup", "Budget", "Hiring", "Roadmap")):
        manager.create_entry(session, f"# {word}\n\nWork thing {i}.", category_name="Work", tags=["work"])
    for word in ("Curry", "Soup"):
        manager.create_entry(session, f"# {word}\n\nA recipe.", category_name="Recipes", tags=["recipe"])
    session.commit()
    return ai_client


def _cards(client, said):
    with client.stream("POST", "/chat/stream", json={"question": said, "use_tools": True}) as response:
        assert response.status_code == 200
        events = [json.loads(line) for line in response.iter_lines() if line]
    return [e for e in events if e["type"] == "act" and e.get("steps")], events


@pytest.mark.parametrize("said", [
    "delete one of my work notes",
    "delete any one of my work notes",
    "delete one of the notes tagged work",
    "delete one of my notes tagged work",
    "move one of my work notes to Home",
    "pin one of my work notes",
    "archive one of my work notes",
    "tag one of my work notes urgent",
    "take the work tag off one of my work notes",
    "delete 2 of my work notes",
    "delete two of my work notes",
    "delete some of my work notes",
    "delete a few of my work notes",
    "delete half of my work notes",
    "delete a work note",
    "delete 3 recipe notes",
    "please bin two work notes",
    "delete one of my recipes",
])
def test_fewer_than_the_set_asks_which(seeded, said):
    cards, events = _cards(seeded, said)
    assert not cards, cards
    assert "“" in "".join(e.get("delta", "") + e.get("line", "") + e.get("text", "") for e in events)


@pytest.mark.parametrize(("said", "count"), [
    ("delete 2 recipe notes", 2),
    ("delete two of my recipe notes", 2),
    ("delete all four of my work notes", 4),
    ("delete my 2 newest work notes", 2),
])
def test_the_whole_count_or_an_end_still_plans(seeded, said, count):
    cards, events = _cards(seeded, said)
    assert cards, events
    assert len(cards[0]["steps"]) == count or str(count) in cards[0]["label"]
