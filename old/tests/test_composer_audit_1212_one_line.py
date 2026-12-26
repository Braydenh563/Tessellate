"""Composer audit 2026-12-12 row 20, the rest (L-chat-489): a budget note of
one line of short sentences ("Rent 1800. Groceries 380. Eating out 90.") was
read as a list, its first sentence the lead and the rest "Also"; "what are my
runs" led with "Serverless means you run functions", which only says the
verb. The line is said whole; a note filed under the word leads. Fixed clock."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def _ask(client, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return _chat(client, question)["text"]


def test_a_one_line_budget_is_said_whole(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what is my budget")
    #: Read aloud: "Your Budget November note says: Rent 1800. Groceries 380. Eating out 90."
    assert "Rent 1800. Groceries 380. Eating out 90." in said, said
    assert "Also" not in said, said


def test_runs_lead_with_the_running_notes(client, session, monkeypatch):
    said = _ask(client, session, monkeypatch, "what are my runs")
    #: Read aloud: "You ran 5km in 27:40 along the river."
    assert "5km" in said and "Serverless" not in said, said
