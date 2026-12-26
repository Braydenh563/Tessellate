"""The oldest and newest tasks and checklist items are answered, by when each was added (L-chat-7412)."""

from __future__ import annotations

import pytest

from tests import _composer_book as nb
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

OPEN_REMINDERS = sorted((r for r in nb.REMINDERS if r.done is None), key=lambda r: r.made)


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


def _lines(client, question: str, box: dict) -> list[str]:
    said = _ask(client, question, **box)["text"]
    return [line for line in said.split("\n") if line.startswith("- ")]


@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
@pytest.mark.parametrize("question,first", [
    ("the oldest checklist items", "Packing list"), ("what are my oldest checklist items", "Packing list"), ("oldest 3 checklist items", "Packing list"),
    ("show me my longest standing checklist items", "Packing list"), ("which checklist item has been open the longest", "Packing list"),
    ("newest checklist items", "Harbor launch checklist"), ("my latest checklist items", "Harbor launch checklist"),
])
def test_checklist_items_by_age(client, book, box, question, first):
    lines = _lines(client, question, box)
    assert lines and first in lines[0], lines


@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
@pytest.mark.parametrize("question,oldest", [
    ("the oldest tasks", True), ("what are my oldest tasks", True), ("oldest open task", True), ("which task has been open the longest", True),
    ("my longest standing todos", True), ("what are my longest open to dos", True), ("newest tasks", False), ("my most recent tasks", False),
])
def test_tasks_by_age(client, book, box, question, oldest):
    lines = _lines(client, question, box)
    assert lines, question
    reminder = OPEN_REMINDERS[0 if oldest else -1]
    notes = "Packing list" if oldest else "Harbor launch checklist"
    assert reminder.text in lines[0] or notes in lines[0], lines
    assert "Zanzibar" not in "\n".join(lines)


@pytest.mark.parametrize("question", ["the oldest tasks", "oldest open task", "which task has been open the longest"])
def test_statistics_answers_it_too_without_links(client, book, question):
    said = client.post("/statistics/ask", json={"question": question}).json()["text"]
    assert said.startswith("Your oldest open task") and "](" not in said and "Zanzibar" not in said, said
    assert OPEN_REMINDERS[0].text in said or "Packing list" in said, said
