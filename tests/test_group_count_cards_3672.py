"""The count cards under the per week, per tag and per category tables (L-chat-3672); the table itself is in the words."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.core.database import Entry
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat


@pytest.mark.parametrize(("ask", "label"), [("how many notes per tag", "Tags"), ("how many notes per week", "Weeks"), ("how many notes per category", "Categories")])
def test_a_grouped_table_has_its_count_cards_under_it(client, session, monkeypatch, ask, label):
    pin_clock(monkeypatch, NOW)
    for i, tag in enumerate(("garden", "garden", "work")):
        session.add(Entry(content=f"Note {i} #{tag}", tags=f'["{tag}"]', created_at=(NOW - dt.timedelta(days=8 * i)).replace(tzinfo=None)))
    session.commit()
    for i, category in enumerate(("Home", "Work", "Work")):
        client.post("/entries", json={"content": f"Filed {i}", "category": category})
    reply = _chat(client, ask)
    layouts = [p["layout"] for p in reply.get("panel", []) if p.get("layout")]
    assert [b["kind"] for b in layouts] == ["tiles"], layouts
    cards = {c["label"]: c["value"] for c in layouts[-1]["items"]}
    #: The notes filed nowhere are no tag and no category.
    assert label == "Weeks" or cards[label] == 2, cards
    assert cards[label] >= 2 and cards["All notes" if label == "Tags" else "Notes"] >= 3, cards
