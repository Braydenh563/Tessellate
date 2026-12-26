"""A request about anything through `/chat/stream` with no model (L-chat-8402): answered, credited, and never in
front of the notebook's own answer."""

from __future__ import annotations

import json

import pytest

from tessellate.entry import manager


def _ask(client, question: str, **body) -> tuple[str, list[dict]]:
    with client.stream("POST", "/chat/stream", json={"question": question, **body}) as response:
        assert response.status_code == 200
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer"), events


@pytest.mark.parametrize(("question", "held"), [
    ("teach me the quadratic equation", "ax² + bx + c = 0"),
    ("solve x^2-5x+6=0", "x = 3"),
    ("solv 4x - 9 = 2x + 5 pls", "x = 7"),
    ("write a python function to reverse a string", "def "),
    ("proofread: I recieved teh letter", "“recieved”"),
    ("what should i do with my life", "value"),
])
def test_a_general_request_is_answered(client, question, held):
    said, events = _ask(client, question)
    assert held in said
    assert "Reading that as" not in said


def test_general_knowledge_is_credited_in_the_answer_and_the_trail(client):
    said, events = _ask(client, "explain photosynthesis")
    assert "not from your notes" in said
    assert "built into the app" in json.dumps(events)


def test_a_note_on_the_subject_comes_first(client, session):
    manager.create_entry(session, "# Photosynthesis\n\nMs Hale says the light reactions are on the test on the 9th.")
    session.commit()
    said, _ = _ask(client, "what is photosynthesis")
    assert "Ms Hale" in said


def test_a_note_that_only_mentions_it_is_offered_after(client, session):
    manager.create_entry(session, "# Garden log\n\nThe fern by the window barely gets light for photosynthesis.")
    session.commit()
    said, _ = _ask(client, "what is photosynthesis")
    assert "not from your notes" in said and "Garden log" in said


def test_an_act_keeps_its_own_words_and_the_rest_is_answered(client):
    said, events = _ask(client, "remind me to buy eggs tomorrow and tell me how to boil one")
    assert "tell me how" not in json.dumps([e for e in events if e["type"] != "answer"]).lower().replace("remind me to buy eggs tomorrow and tell me how to boil one", "")
    assert "boil" in said.lower()


def test_an_emergency_is_answered_whatever_is_attached(client, session):
    note = manager.create_entry(session, "# Lisbon\n\nTwo nights in Alfama.")
    session.commit()
    said, _ = _ask(client, "my friend is choking what do i do", note_ids=[note.id])
    assert "back" in said.lower() and "emergency" in said.lower()
