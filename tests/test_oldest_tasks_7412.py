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


def _first(client, question: str, box: dict) -> str:
    """The task the answer names first: a list's top line, or the one sentence for one task."""
    said = _ask(client, question, **box)["text"]
    assert "Zanzibar" not in said, said
    return next((line for line in said.split("\n") if line.startswith("- ")), said)


#: A goal's step is a checklist item, as Statistics counts it: the oldest is the marathon's race, of January.
OLDEST_BOX, NEWEST_BOX = "Race in Hobart", "Harbor launch checklist"


@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
@pytest.mark.parametrize("question,first", [
    ("the oldest checklist items", OLDEST_BOX), ("what are my oldest checklist items", OLDEST_BOX), ("oldest 3 checklist items", OLDEST_BOX),
    ("show me my longest standing checklist items", OLDEST_BOX), ("which checklist item has been open the longest", OLDEST_BOX),
    ("newest checklist items", NEWEST_BOX), ("my latest checklist items", NEWEST_BOX),
])
def test_checklist_items_by_age(client, book, box, question, first):
    assert first in _first(client, question, box)


@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
@pytest.mark.parametrize("question,oldest", [
    ("the oldest tasks", True), ("what are my oldest tasks", True), ("oldest open task", True), ("which task has been open the longest", True),
    ("my longest standing todos", True), ("what are my longest open to dos", True), ("newest tasks", False), ("my most recent tasks", False),
])
def test_tasks_by_age(client, book, box, question, oldest):
    said = _first(client, question, box)
    assert OPEN_REMINDERS[0 if oldest else -1].text in said or (OLDEST_BOX if oldest else NEWEST_BOX) in said, said


@pytest.mark.parametrize("question", ["the oldest tasks", "oldest open task", "which task has been open the longest"])
def test_statistics_answers_it_too_without_links(client, book, question):
    said = client.post("/statistics/ask", json={"question": question}).json()["text"]
    assert "oldest" in said.split("\n")[0] and "](" not in said and "Zanzibar" not in said, said
    assert OPEN_REMINDERS[0].text in said or OLDEST_BOX in said, said
