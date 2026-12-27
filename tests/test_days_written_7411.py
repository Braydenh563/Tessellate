"""Days written in a span are counted as days, however they are asked (L-chat-7411): most wordings counted notes."""

from __future__ import annotations

import pytest

from tests import _composer_book as nb
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

SAME = {
    "how many days did I write in september": [
        "how many days in september have notes", "how many days in september did i write", "number of days i wrote in september",
        "count the days i wrote in september", "on how many days did I make notes in september", "how many days did i add a note in september",
        "the number of days in september with notes", "how many days have notes in september", "on how many days in september did i write something",
        "count the days in september i added notes",
    ],
}


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


def _said(client, question: str, route: str) -> str:
    if route == "stats":
        return client.post("/statistics/ask", json={"question": question}).json()["text"]
    return _ask(client, question, **({} if route == "chat" else {"notes_only": True, "answer_from": "notes"}))["text"]


@pytest.mark.parametrize("route", ["chat", "ask", "stats"])
@pytest.mark.parametrize("known,asked", [(known, asked) for known, others in SAME.items() for asked in others])
def test_days_written_are_counted_as_days(client, book, route, known, asked):
    said = _said(client, asked, route)
    assert said.startswith("On ") and " day" in said, said
    assert said == _said(client, known, route)


@pytest.mark.parametrize("question", ["how many notes did i write in september", "how many days until christmas", "how many days since 1 september"])
def test_the_near_questions_keep_their_own_answers(client, book, question):
    assert not _said(client, question, "chat").startswith("On ")
