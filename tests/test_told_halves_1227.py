"""A line that names two jobs is not done when one of them is (L-chat-7963)."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import told_halves
from tessellate.entry import manager


@pytest.fixture
def chat(client, session, monkeypatch):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    for text in ("I need to renew the passport and call the vet.", "I need to buy salt and pepper."):
        manager.create_entry(session, text)
    session.commit()
    turns: list[dict] = []

    def ask(question: str) -> tuple[str, list[str]]:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": turns[-6:]}) as reply:
            events = [json.loads(line) for line in reply.iter_lines() if line]
        said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        turns.append({"question": question, "answer": said})
        return said, [a for e in events if e["type"] == "offer" for a in e["offer"].get("asks", [])]

    return ask


@pytest.mark.parametrize(("line", "named"), [
    ("renew the passport and call the vet", ["renew the passport", "call the vet"]),
    ("Buy milk, post the letter and call Mum", ["Buy milk", "post the letter", "call Mum"]),
    ("buy salt and pepper and call Mum", ["buy salt and pepper", "call Mum"]),
    ("buy salt and pepper", []), ("Meet Tom and Priya", []), ("call the vet", []), ("Terms and conditions", []), ("wash and dry", []),
])
def test_a_line_is_read_in_its_jobs(line, named):
    assert told_halves.parts(line) == named


@pytest.mark.parametrize(("said", "left"), [("I called the vet", "renew the passport"), ("renewed the passport", "call the vet"), ("the vet has been called", "renew the passport")])
def test_one_of_the_two_leaves_the_line_open_and_names_the_rest(chat, said, left):
    """"I called the vet" was told that no open job is about it, and "I renewed the passport" ticked the vet as well."""
    answer, asks = chat(said)
    assert "stays open" in answer and f"with {left} left" in answer, answer
    assert asks == [f"Remind me to {left} tomorrow at 9am", "Tick off renew the passport and call the vet"]
    card, _ = chat(asks[0])
    assert left in card.lower() and "remind" in card.lower(), card


def test_the_whole_line_can_be_ticked_from_there(chat):
    _, asks = chat("I called the vet")
    answer, _ = chat(asks[1])
    assert "Confirm" in answer and "passport and call the vet" in answer, answer


def test_both_told_is_the_line_done(chat):
    answer, _ = chat("I renewed the passport and called the vet")
    assert "stays open" not in answer and "Mark it done?" in answer, answer


def test_a_job_of_its_own_is_offered_before_the_shared_line(chat, session):
    manager.create_entry(session, "I need to call the vet.")
    session.commit()
    answer, _ = chat("I called the vet")
    assert "Mark it done?" in answer and "passport" not in answer, answer


def test_two_things_of_one_doing_are_one_job(chat):
    answer, _ = chat("I bought the salt and pepper")
    assert "Mark it done?" in answer, answer
