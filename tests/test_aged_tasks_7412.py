"""The oldest and newest of what is not ticked off (L-chat-7412): Chat found nothing in the notes for "the oldest
tasks", and Statistics did not read it. Measured through `/chat/stream` with no model and a fixed clock."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import aged_tasks
from tessellate.core.database import Entry, Reminder
from tests._clock import pin_clock

NOW = datetime(2026, 10, 27, 9, 30)


@pytest.fixture(autouse=True)
def _notebook(monkeypatch, session):
    pin_clock(monkeypatch, NOW)
    session.add(Entry(content="# Harbor plan\n- [ ] book the ferry\n- [x] pay deposit", created_at=datetime(2026, 3, 2, 10)))
    session.add(Entry(content="# Garden\n- [ ] prune roses\n- [ ] order compost", created_at=datetime(2026, 5, 14, 9)))
    session.add(Reminder(text="call mum", due_at=datetime(2026, 10, 24, 9), created_at=datetime(2026, 10, 14, 9)))
    session.add(Reminder(text="old chore", due_at=datetime(2025, 12, 1), done=True, created_at=datetime(2025, 11, 21)))
    session.commit()


def _say(client, *turns: str) -> str:
    history: list[dict] = []
    said = ""
    for turn in turns:
        response = client.post("/chat/stream", json={"question": turn, "history": history, "use_tools": False})
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
        said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        history.append({"question": turn, "answer": said})
    return said


@pytest.mark.parametrize("question", [
    "the oldest tasks", "what are my oldest tasks?", "show me the oldest tasks", "list my oldest to-dos", "oldest open tasks",
    "longest standing tasks", "first tasks I wrote", "my tasks oldest first", "sort my tasks by age", "oldest unfinished tasks",
])
def test_the_oldest_tasks_are_listed_oldest_first(client, question):
    said = _say(client, question)
    assert said.index("book the ferry") < said.index("prune roses") < said.index("call mum"), said
    assert "pay deposit" not in said


@pytest.mark.parametrize("question", [
    "oldest checklist items", "oldest unchecked items", "what's the oldest thing on my checklists", "oldest items on my to-do list",
])
def test_checklist_items_leave_the_reminders_out(client, question):
    said = _say(client, question)
    assert said.startswith("Your open checklist items, oldest first:") and "call mum" not in said, said


@pytest.mark.parametrize("question", [
    "what is my oldest task", "which task has been open the longest", "what have I been putting off the longest", "oldest todo",
])
def test_one_task_is_one_sentence(client, question):
    assert _say(client, question) == "Your oldest open task is “book the ferry”, in [Harbor plan](#/notes/1), written 2 March, eight months ago."


@pytest.mark.parametrize(("turns", "has"), [
    (("what is my oldest task", "and the newest one"), "newest open task is “call mum”, a reminder set 14 October"),
    (("what is my oldest task", "and the newest one", "what about the done ones"), "newest done task is “pay deposit”"),
    (("oldest tasks", "show me 2"), "Your two oldest open tasks:"),
    (("oldest tasks", "just the newest"), "Your open tasks, newest first:"),
    (("newest checklist items",), "Your open checklist items, newest first:"),
    (("list my 2 oldest tasks",), "And 2 newer."),
    (("oldest done tasks",), "Your done tasks, oldest first:"),
])
def test_follow_ons_change_the_list_before(client, turns, has):
    assert has in _say(client, *turns)


def test_statistics_reads_it_too(client):
    body = client.post("/statistics/ask", json={"question": "the oldest tasks"}).json()
    assert body["text"].index("book the ferry") < body["text"].index("call mum") and "](" not in body["text"], body["text"]


def test_nothing_open_is_said(client, session):
    session.query(Entry).delete()
    session.query(Reminder).delete()
    session.commit()
    assert _say(client, "the oldest tasks") == "You have no open tasks."


@pytest.mark.parametrize("question", [
    "what is my oldest note", "my oldest reminders", "3 oldest notes", "show me 3", "ok", "the newest", "first", "what tasks do I have",
])
def test_other_questions_are_left_alone(question):
    assert aged_tasks.asked(question) is None


@pytest.mark.parametrize("box", ["- [ ] book the vet", "- [ ] book the **vet**"])
def test_a_task_a_later_note_records_as_done_is_in_neither_answer(client, session, box):
    session.add(Entry(content=f"# Cat\n{box}", created_at=datetime(2026, 1, 5, 10)))
    session.add(Entry(content="I booked the vet this morning.", created_at=datetime(2026, 2, 5, 10)))
    session.commit()
    counted = client.post("/statistics/ask", json={"question": "the oldest tasks"}).json()["text"]
    for said in (_say(client, "the oldest tasks"), counted):
        assert "vet" not in said and "book the ferry" in said, said


def test_the_oldest_task_is_checked_past_the_newest_notes_too(client, session):
    """The note with the box is older than the 400 notes a chat turn reads."""
    session.add(Entry(content="# Cat\n- [ ] book the vet", created_at=datetime(2024, 1, 5, 10)))
    session.add_all(Entry(content=f"Day {n}, nothing much.", created_at=datetime(2025, 1, 5, 10)) for n in range(400))
    session.add(Entry(content="I booked the vet this morning.", created_at=datetime(2026, 2, 5, 10)))
    session.commit()
    assert "book the ferry" in _say(client, "what is my oldest task")
