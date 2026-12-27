"""L-chat-636: boards read as rows (the table reader since L-chat-7400). "My boards", "boards I made in December",
"how many mind maps do I have", "my boards as a table" list the boards by date, kind and item count, model or none.
L-chat-642 in the same file: a run filter says "runs over 10 km", and "how long was my last run" and "tell me about my runs"
are the run reader's. Fixed clock."""

from __future__ import annotations

import datetime as dt
import re

import pytest

from tests._clock import pin_clock
from tests._rows_1227 import add_boards, answered
from tests.test_chat_quiz_route_l283 import _chat

NOW = dt.datetime(2026, 12, 13, 10, 0)
BOARDS = [
    {"id": 1, "title": "Roadmap", "kind": "board", "created_at": dt.datetime(2026, 12, 3), "updated_at": dt.datetime(2026, 12, 9), "items": 12},
    {"id": 2, "title": "Trip ideas", "kind": "map", "created_at": dt.datetime(2026, 12, 10), "updated_at": dt.datetime(2026, 12, 10), "items": 7},
    {"id": 3, "title": "Old sketch", "kind": "board", "created_at": dt.datetime(2026, 11, 2), "updated_at": dt.datetime(2026, 11, 2), "items": 0},
]


@pytest.fixture
def say(session):
    add_boards(session, BOARDS)
    return lambda question: answered(session, question, NOW)


@pytest.mark.parametrize("question", ["my boards", "show me my boards", "list my boards"])
def test_my_boards_lists_every_board_newest_first(say, question):
    said = say(question)
    assert said.startswith("You have 3 boards, newest first:")
    assert said.index("Trip ideas") < said.index("Roadmap") < said.index("Old sketch")
    assert "mind map, 7 items" in said and "whiteboard, 0 items" in said, said


def test_a_month_keeps_the_boards_made_in_it(say):
    said = say("boards I made in December")
    assert said.startswith("You have 2 boards made in December") and "Old sketch" not in said, said


@pytest.mark.parametrize(("question", "said"), [
    ("how many mind maps do I have", "You have 1 mind map."), ("how many boards do I have", "You have 3 boards: 2 whiteboards and 1 mind map."),
    ("how many whiteboards do I have", "You have 2 whiteboards."),
])
def test_a_count_says_the_kind_asked(say, question, said):
    assert say(question).startswith(said)


def test_a_table_has_the_kind_and_the_item_count(say):
    said = say("my boards as a table with kind and items")
    assert "| Board | Kind | Items |" in said, said
    assert re.search(r"\| \[\*\*Roadmap\*\*\]\(#/library/board/\d+\) \| whiteboard \| 12 \|", said), said


@pytest.mark.parametrize("question", ["my biggest boards first", "my boards sorted by items", "my top 2 boards by items"])
def test_the_biggest_boards_lead_by_the_item_count(say, question):
    said = say(question)
    assert said.index("Roadmap") < said.index("Trip ideas")


def test_the_smallest_boards_first_is_an_order_not_the_first_board(say):
    said = say("my smallest boards first")
    assert said.index("Old sketch") < said.index("Trip ideas") < said.index("Roadmap")


@pytest.fixture
def chat(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    for name, kind, cards in (("Roadmap", "board", 2), ("Trip ideas", "map", 1)):
        board = client.post("/whiteboard/boards", json={"name": name, "type": kind}).json()
        for i in range(cards):
            entry = client.post("/entries", json={"content": f"card {name} {i}"}).json()
            client.post("/whiteboard/nodes", json={"board_id": board["id"], "entry_id": entry["id"], "x": 40.0 * i, "y": 90.0})
    return lambda q: _chat(client, q)["text"].strip()


def test_the_chat_lists_the_boards_with_their_item_counts(chat):
    said = chat("my boards as a table")
    assert "Roadmap" in said and "Trip ideas" in said and "| 2 |" in said and "mind map" in said, said
    assert chat("how many mind maps do I have") == "You have 1 mind map."


def test_a_private_board_is_left_out(client, session, chat):
    from tessellate.core.database import Entry

    board = session.query(Entry).filter(Entry.is_board == True).first()  # noqa: E712
    board.is_private = True
    session.commit()
    assert "Three" not in chat("how many boards do I have")


@pytest.fixture
def runs(client, session, monkeypatch):
    from tests._seed_runs_1213 import NOW, seed

    pin_clock(monkeypatch, NOW)
    seed(session)
    return lambda q: _chat(client, q)["text"].strip()


def test_a_distance_filter_says_the_unit_once(runs):
    said = runs("runs over 10 km")
    assert said.startswith("One run over 10 km, newest first:") and "with over" not in said and "about" not in said, said


def test_how_long_was_my_last_run_names_the_latest_run(runs):
    assert runs("how long was my last run") == "You ran 3.1 miles on 6 December in 31 minutes, your last run."


def test_tell_me_about_my_runs_lists_the_runs(runs):
    said = runs("tell me about my runs")
    assert said.startswith("7 runs, oldest first:") and "6 December, 3.1 miles" in said, said
