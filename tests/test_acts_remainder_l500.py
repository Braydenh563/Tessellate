"""L-chat-500, the acts the 2026-12-12 composer audit found unread that commit 722326e left: a named board,
a table, and the graph view.

"add a card to the Japan board" names a board, so the card goes on that board, not the default one; with no
note named it asks which. "make a table of my budget" is a writing ask, so it says a model is needed, as
"draft an email" does. "show me the graph" opens the graph view; it is not a chart ask.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, commands, composer_graph, writing_acts
from tessellate.core.database import WhiteboardNode
from tests._clock import pin_clock

NOW = datetime(2026, 12, 12, 10, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _board(client, name: str) -> int:
    made = client.post("/whiteboard/boards", json={"name": name, "type": "board"})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def test_a_note_put_on_a_named_board_lands_on_that_board(client, session):
    japan = _board(client, "Japan")
    client.post("/entries", json={"content": "# Sushi places\n\nTsukiji, Ginza"})
    planned = acts.preview(session, acts.parse("put the sushi places note on the Japan board", NOW))
    assert planned.get("card") and "Japan" in planned["card"]["label"], planned
    assert planned["card"]["steps"][0]["arguments"].get("board_id") == japan
    commands.run(session, planned["card"]["steps"])
    assert session.query(WhiteboardNode).filter_by(board_id=japan).count() == 1


@pytest.mark.parametrize("said", ["add a card to the Japan board", "add a new card to my Japan board"])
def test_a_card_for_a_named_board_with_no_note_asks_which_note(client, session, said):
    _board(client, "Japan")
    planned = acts.preview(session, acts.parse(said, NOW))
    assert not planned.get("card") and "Which note" in planned["line"] and "Japan" in planned["line"], planned


def test_a_board_that_is_not_there_is_said_so(client, session):
    planned = acts.preview(session, acts.parse("add a card to the Nowhere board", NOW))
    assert planned["line"] == "I found no board called “Nowhere”.", planned


def test_the_plain_whiteboard_still_takes_a_note(client, session):
    client.post("/entries", json={"content": "# Sushi places\n\nTsukiji"})
    planned = acts.preview(session, acts.parse("put the sushi places note on the whiteboard", NOW))
    assert planned.get("card") and "board_id" not in planned["card"]["steps"][0]["arguments"], planned


@pytest.mark.parametrize("said", ["make a table of my budget", "can you create a table from my budget note", "turn my budget into a table"])
def test_a_table_ask_is_a_writing_ask(said):
    assert writing_acts.matches(said)


@pytest.mark.parametrize("said", ["show me the graph", "open the graph", "show my graph view"])
def test_showing_the_graph_is_not_a_chart_ask(said):
    assert not composer_graph.asks(said)


def test_a_chart_ask_is_still_one():
    assert composer_graph.asks("make a bar chart of my spending")
