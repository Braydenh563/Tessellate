"""Quiz in Chat (L-chat-283, CHAT_PLAN decision 82).

The owner, 2026-12-05: "quiz me" and "quiz" in Chat answered "Counted your
notes: You have 42 notes" with a category table. A quiz or flashcard ask is
the app's quiz flow in Chat, model or none (decision 82's parity), ahead of a
count, a list and a note search; with no topic it asks which topic, category,
tags or notes to use."""
from __future__ import annotations

import datetime as dt
import json

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock

NOW = dt.datetime(2026, 10, 21, 10, 0, 0)
LECTURE = (
    "# Lecture 5: Operating systems\n\n"
    "An **operating system** is software that manages hardware and software resources. A **process** is a program in execution.\n\n"
    "## Scheduling\n\nScheduling decides which process runs next. Round robin gives each process a fixed time slice. "
    "Priority scheduling runs the most important first.\n\n"
    "## Memory\n\n- Paging splits memory into fixed blocks\n- Segmentation splits memory by purpose\n- A page fault happens when a page is not in RAM\n"
)
DATABASES = (
    "# Lecture 6: Databases\n\nA **primary key** is a column that uniquely identifies each row. **Normalisation**: removing repeated data across tables.\n\n"
    "## Joins\n\nAn inner join keeps rows that match in both tables.\n"
)


def _seed(session, monkeypatch) -> None:
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, LECTURE, "Uni")
    manager.create_entry(session, DATABASES, "Uni")
    manager.create_entry(session, "# Errands\n\n- [ ] Buy a notebook", "Home")
    session.commit()


def _chat(client, question: str, history: list | None = None) -> dict:
    """A Chat turn (tools on, the Chat tab's default)."""
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history or [], "use_tools": True}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
    events["said"] = json.dumps(events)
    return events


@pytest.fixture(params=["model", "none"])
def chat(request, session, monkeypatch):
    """Chat with a model up (one that would count notes if asked) or none."""
    if request.param == "model":
        fake = request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        fake.calls(("count_notes", {}))
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    _seed(session, monkeypatch)
    return lambda q, h=None: _chat(client, q, h)


@pytest.mark.parametrize("question", ["quiz", "quiz me", "Quiz me", "test me", "quiz me please"])
def test_a_bare_quiz_ask_asks_which_source(chat, question):
    events = chat(question)
    assert "Counted your notes" not in events["said"]
    said = events["text"]
    assert "question 1 of" not in said, said
    for word in ("topic", "category", "tag", "note"):
        assert word in said.lower(), (word, said)
    asks = [a for e in events.get("asks", []) for a in e.get("asks", [])] or json.dumps(events.get("suggestions", ""))
    assert "Quiz me on" in json.dumps(asks) or "Quiz me on" in events["said"], events["said"][:600]


@pytest.mark.parametrize("question", ["quiz me on operating systems", "Quiz me on lecture 6", "test me on databases"])
def test_a_quiz_on_a_topic_starts_the_quiz(chat, question):
    events = chat(question)
    assert "Counted your notes" not in events["said"]
    assert "**Quiz on Lecture" in events["text"] and "question 1 of" in events["text"], events["text"][:400]


def test_make_flashcards_is_the_study_flow(chat):
    events = chat("make flashcards")
    assert "Counted your notes" not in events["said"]
    said = events["text"].lower()
    assert "category" in said and "tag" in said, said


def test_a_quiz_answer_keeps_the_quiz_with_a_model(chat):
    first = chat("quiz me on lecture 5 with 3 questions")["text"]
    assert "question 1 of 3" in first
    second = chat("skip", [{"question": "quiz me on lecture 5 with 3 questions", "answer": first}])
    assert "question 2 of 3" in second["text"], second["text"][:400]
    assert "Counted your notes" not in second["said"]


def _ask_turn(client, question: str, history: list | None = None) -> dict:
    events: dict[str, list] = {}
    body = {"question": question, "history": history or [], "notes_only": True, "answer_from": "notes"}
    with client.stream("POST", "/chat/stream", json=body) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
    return events


@pytest.mark.parametrize("question", ["quiz me on lecture 5", "make flashcards from lecture 6"])
def test_the_ask_box_runs_a_quiz_itself(client, session, monkeypatch, question):
    """L-chat-396: Ask hosts the quiz flow, as Chat does (it was a hand-off to Chat under decision 82, which
    moved when the owner asked every surface to comply)."""
    _seed(session, monkeypatch)
    said = _ask_turn(client, question)["text"]
    assert "run in Chat now" not in said and ("question 1 of" in said or "**Q:**" in said or "Flashcards from" in said), said


def test_the_ask_box_carries_a_quiz_turn_to_turn(client, session, monkeypatch):
    _seed(session, monkeypatch)
    first = _ask_turn(client, "quiz me on lecture 5 with 3 questions")["text"]
    assert "question 1 of 3" in first
    second = _ask_turn(client, "skip", [{"question": "quiz me on lecture 5 with 3 questions", "answer": first}])["text"]
    assert "question 2 of 3" in second, second[:300]
