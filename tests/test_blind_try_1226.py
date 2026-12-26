"""What a first-time user met on 2026-12-26 with no model: food read as old notes, the Guide's "what is a board" led by a
line on dropping a PDF, and "pin my note" with one attached asked which note."""

from __future__ import annotations

import json

import pytest

from tessellate.core.database import Entry
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("question", ["why does bread go stale", "what makes crisps go stale"])
def test_food_going_stale_is_not_about_old_notes(client, session, question):
    session.add(Entry(content="Bought crisps for the party"))
    session.commit()
    assert "untouched" not in _chat(client, question, [])["text"]


def test_stale_notes_are_still_counted(client, session):
    session.add(Entry(content="Bought crisps for the party"))
    session.commit()
    assert "untouched" in _chat(client, "which notes have gone stale", [])["text"]


@pytest.mark.parametrize(
    ("question", "says"),
    [
        ("what is a board", "A board is a pannable canvas"),
        ("what is a tag", "suggests tags"),
        ("what is a category", "files each note into a category"),
        ("what are properties", "A note can carry properties"),
        ("what is a property", "A note can carry properties"),
        ("what is the bin", "goes to the bin, where Restore brings it back"),
        ("what is a space", "A space is a separate notebook"),
    ],
)
def test_the_guide_with_no_model_says_what_a_thing_is(client, question, says):
    said = client.post("/help/ask", json={"question": question, "history": []}).json()["content"]
    assert says in said.split("\n")[0], said


@pytest.mark.parametrize("said", ["pin my note", "pin this note", "delete my note"])
def test_the_attached_note_is_the_one_acted_on(client, session, said):
    session.add_all([kept := Entry(content="Aunt Marjorie is visiting in August"), Entry(content="Plumber came")])
    session.commit()
    reply = client.post("/chat/stream", json={"question": said, "note_ids": [kept.id]}).text
    acted = [json.loads(line) for line in reply.splitlines() if '"type": "act"' in line]
    assert acted and acted[0]["items"] == ["Aunt Marjorie is visiting in August"], reply


def test_a_question_on_an_attached_note_is_not_general_knowledge(client, session):
    session.add(kept := Entry(content="Aunt Marjorie is visiting in August"))
    session.commit()
    reply = client.post("/chat/stream", json={"question": "who is coming in august", "note_ids": [kept.id]}).text
    assert "general knowledge" not in reply, reply


def test_from_anyone_is_not_part_of_what_was_bought(client, session):
    session.add_all([Entry(content="Bought a second-hand bike from Len for £140."), Entry(content="Plumber came")])
    session.commit()
    assert "Len" in _chat(client, "did i buy a bike from anyone", [])["text"]


@pytest.mark.parametrize("attached", [True, False])
def test_who_is_coming_finds_who_is_visiting(client, session, attached):
    session.add_all([kept := Entry(content="Aunt Marjorie is visiting in August, she wants the garden room."), Entry(content="Plumber came")])
    session.commit()
    reply = client.post("/chat/stream", json={"question": "who is coming in august", "note_ids": [kept.id] if attached else []}).text
    said = "".join(json.loads(line).get("delta", "") for line in reply.splitlines() if '"type": "answer"' in line)
    assert "Marjorie" in said and "Plumber" not in said, said
