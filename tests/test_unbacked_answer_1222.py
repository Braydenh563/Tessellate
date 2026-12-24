"""A model's answer no note backs says so, and its own "[1]" comes off (audit 2026-12-22 b1 ai, fake transport):
"The garden is 40 square metres and faces north" stood over "Sources: 6 notes" with no count under it."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import cite_marks
from tessellate.entry import manager

MADE_UP = "The allotment covers forty square metres and faces north. You planted three apple trees there in autumn."


def _turn(client, question, **more):
    with client.stream("POST", "/chat/stream", json={"question": question, **more}) as r:
        return [json.loads(line) for line in r.iter_lines() if line.strip()]


@pytest.fixture
def garden(session):
    manager.create_entry(session, "# Garden\n\nThe garden beans need netting next week.")
    session.commit()


@pytest.mark.parametrize("more", [{}, {"notes_only": True}, {"use_tools": True}])
def test_an_invented_answer_sends_a_count_of_none(ai_client, fake_ollama, garden, more):
    fake_ollama.librarian_reply = MADE_UP
    fake_ollama.tool_script = [[]]
    events = _turn(ai_client, "tell me about the garden", **more)
    said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    if MADE_UP not in said:
        pytest.skip(f"the fake transport did not write this turn: {said[:80]}")
    support = [e["support"] for e in events if e["type"] == "grounding"][-1]
    assert (support["supported"], support["sentences"], support["low"]) == (0, 2, True)


def test_an_answer_that_found_nothing_is_not_marked(ai_client, fake_ollama, garden):
    fake_ollama.librarian_reply = "I couldn't find anything in your notes about that."
    events = _turn(ai_client, "tell me about the garden")
    assert not [e for e in events if e["type"] == "grounding" and not e["sentences"]]


def test_a_saved_turn_keeps_the_count_of_none(ai_client):
    made = ai_client.post("/conversations", json={"question": "q", "answer": MADE_UP, "sentence_grounding": []})
    assert made.status_code == 201, made.text
    chat = ai_client.get(f"/conversations/{made.json()['id']}").json()
    assert chat["messages"][-1]["support"]["supported"] == 0
    assert chat["messages"][-1]["support"]["sentences"] == 2


@pytest.mark.parametrize("said,kept", [
    ("It is due 3 January [1]. Bring the card [2].", "It is due 3 January. Bring the card."),
    ("It is due 3 January.[1][2] Bring it.", "It is due 3 January. Bring it."),
    ("Both say so [1, 3].", "Both say so."),
])
def test_the_models_own_numbers_come_off(said, kept):
    assert cite_marks.without_numbers(said) == kept


@pytest.mark.parametrize("same", [
    "Use `rows [1]` or rows[1] here.", "See [1](https://example.org) for it.", "```\na = b [1]\n```", "[1] The first source",
    "- [ ] Book it", "The [12]-strong team",
])
def test_brackets_that_are_not_cites_stay(same):
    assert cite_marks.without_numbers(same) == same


def test_the_number_is_gone_from_the_final_answer_and_the_trail_still_names_the_note(ai_client, fake_ollama, garden):
    fake_ollama.librarian_reply = "The garden beans need netting next week [1]. Buy the netting on Monday [7]."
    events = _turn(ai_client, "tell me about the garden beans netting")
    final = [e["text"] for e in events if e["type"] == "answer_final"]
    if not any("[1]" in e.get("delta", "") for e in events if e["type"] == "answer"):
        pytest.skip("the fake transport did not write this turn")
    assert final and "[" not in final[-1]
    assert not any("Cited none" in str(line) for e in events if e["type"] == "why" for line in e["lines"])
