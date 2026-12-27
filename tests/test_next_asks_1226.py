"""Under a general answer the buttons ask on about the same thing (L-chat-8402)."""

from __future__ import annotations

import datetime
import json

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)


def _asks(question: str) -> list[str]:
    general = composer_general.answer(question, TODAY)
    assert general is not None, question
    return composer_general.next_asks(general, question)


@pytest.mark.parametrize(("question", "word"), [
    ("can dogs eat grapes", "dogs"), ("how do i fix a dripping tap", "dripping"), ("how do i ask my boss for a raise", "ask"),
    ("how do i get red wine out of carpet", "carpet"), ("why is the sky blue", "blue"),
])
def test_the_next_questions_are_on_the_same_thing(question, word):
    asks = _asks(question)
    assert any(word in a.lower() for a in asks), asks
    assert len(asks) <= 3 and question not in [a.lower() for a in asks]
    assert all(composer_general.answer(a, TODAY) is not None for a in asks), asks


@pytest.mark.parametrize("question", ["what's 18% of 2640", "write a limerick about a cat"])
def test_what_no_card_is_near_offers_none_of_them(question):
    general = composer_general.answer(question, TODAY)
    assert general is None or composer_general.next_asks(general, question) == general.asks


def test_the_app_shows_them(client):
    with client.stream("POST", "/chat/stream", json={"question": "can dogs eat grapes", "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    chips = [a for e in events if e["type"] == "offer" for a in e["offer"].get("asks", [])]
    assert any("dogs" in c for c in chips) and "Notebook statistics" not in chips, chips


@pytest.mark.parametrize(("question", "used"), [
    ("can dogs eat grapes", "neither"), ("how do i fix a dripping tap", "neither"), ("what does rex like", "notes"),
])
def test_the_badge_says_where_the_answer_came_from(client, question, used):
    client.post("/entries", json={"content": "Rex\n\nRex the dog likes the park."})
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    assert [e["used"] for e in events if e["type"] == "source"] == [used]
    assert not any("from" in e or "read_by" in e for e in events)
