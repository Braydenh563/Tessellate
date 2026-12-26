"""L-chat-635: a plain question about a decision that later changed answers the latest one and what it replaced.

"what was the database decision" answered the first decision (MongoDB) though a later note says Postgres.
"""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat
from tests.test_composer_decisions_l627 import _book

LATEST = "The latest decision about the database: Postgres for the reporting service, which replaced MongoDB on 25 November"


@pytest.fixture(params=["none", "model"])
def client_for(request):
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        return request.getfixturevalue("ai_client")
    return request.getfixturevalue("client")


@pytest.mark.parametrize("question", ["what was the database decision", "what did I decide about the database", "what did we decide on the database"])
def test_the_latest_decision_and_what_it_replaced(client_for, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client_for, question)["text"]
    assert said.startswith(LATEST), said
    assert "Before that, on 1 October: MongoDB for the reporting service [**Database choice**]" in said, said


def test_a_later_reversal_wins(client_for, session, monkeypatch):
    _book(session, monkeypatch)
    said = _chat(client_for, "what was the database decision")["text"]
    assert said.startswith("The latest decision about the database: MongoDB for the reporting service's raw event log, "
                           "which replaced Postgres on 6 December (Postgres stays for the reports)"), said
