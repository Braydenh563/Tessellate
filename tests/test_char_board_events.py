"""Characterisation of routes_board_history._board_events (complexity seed L-world-class-916): which item logs are
read (the board's current items plus any the log names), in chunks, and how a log shared with another board
(SQLite reuses a deleted id) is cut down to this board's own part. The repo reads are stand-ins."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.api import routes_board_history as rbh


def _row(entity_id, action, **payload):
    return SimpleNamespace(entity_id=entity_id, action=action, payload=payload or None)


def _after(board_id):
    return {"after": {"board_id": board_id}}


@pytest.fixture()
def run(monkeypatch):
    calls = []

    def go(logs, current=None, named=(), board_id=1):
        def events_of(db, etype, ids):
            calls.append((etype, list(ids)))
            return [r for i in ids for r in logs.get((etype, i), [])]

        monkeypatch.setattr(rbh.whiteboard_repo, "items_logged_on", lambda db, etypes, bid: list(named))
        monkeypatch.setattr(rbh.whiteboard_repo, "events_of", events_of)
        return rbh._board_events(None, board_id, current or {}), calls

    return go


def test_current_items_and_named_ones_are_read_by_kind_in_sorted_chunks(run):
    r1 = _row(2, "created", **_after(1))
    r2 = _row(7, "created", **_after(1))
    out, calls = run(
        {("whiteboard_node", 2): [r1], ("whiteboard_sketch", 7): [r2]},
        current={"node:2": object()},
        named=[("whiteboard_sketch", 7), ("whiteboard_sketch", None)],
    )
    assert out == {"node:2": [r1], "sketch:7": [r2]}
    assert calls == [("whiteboard_node", [2]), ("whiteboard_sketch", [7])]


def test_ids_are_read_five_hundred_at_a_time(run):
    current = {f"node:{i}": object() for i in range(1, 1202)}
    _out, calls = run({}, current=current)
    node_calls = [ids for etype, ids in calls if etype == "whiteboard_node"]
    assert [len(c) for c in node_calls] == [500, 500, 201] and node_calls[0][0] == 1


def test_another_boards_events_are_dropped_and_an_unnamed_row_follows_the_one_before(run):
    other = _row(3, "created", **_after(2))
    mine = _row(3, "created", **_after(1))
    follow = _row(3, "moved")  # names no board: it is where the one before it was
    out, _ = run({("whiteboard_node", 3): [other, mine, follow]}, current={"node:3": object()})
    assert out == {"node:3": [mine, follow]}


def test_a_log_wholly_on_another_board_is_removed(run):
    out, _ = run({("whiteboard_node", 3): [_row(3, "created", **_after(2))]}, current={"node:3": object()})
    assert out == {}


def test_leading_unnamed_rows_wait_for_the_first_board_named(run):
    compacted = _row(4, "compacted")
    named = _row(4, "created", **_after(1))
    out, _ = run({("whiteboard_node", 4): [compacted, named]}, current={"node:4": object()})
    assert out == {"node:4": [compacted, named]}
    out, _ = run({("whiteboard_node", 4): [compacted, _row(4, "created", **_after(5))]}, current={"node:4": object()})
    assert out == {}


def test_the_before_side_names_the_board_when_there_is_no_after(run):
    row = SimpleNamespace(entity_id=5, action="deleted", payload={"before": {"board_id": 1}})
    out, _ = run({("whiteboard_node", 5): [row]}, current={"node:5": object()})
    assert out == {"node:5": [row]}
