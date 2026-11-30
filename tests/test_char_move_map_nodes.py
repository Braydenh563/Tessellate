"""Characterisation of wb_map.move_map_nodes (complexity seed L-world-class-916):
what a batch refuses, what each field leaves alone and the one event it records."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from tessellate.core import deps
from tessellate.core.database_models_more import AuditLog


@pytest.fixture()
def rig(app_state, session):
    from tessellate.api.app import create_app
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    client = TestClient(create_app())
    board = client.post("/whiteboard/boards", json={"name": "M", "type": "map", "layout": "tree-right"}).json()

    def node(parent=None, text="t"):
        made = client.post(
            f"/whiteboard/boards/{board['id']}/nodes", json={"kind": "topic", "parent_id": parent, "text": text}
        )
        assert made.status_code == 201, made.text
        return made.json()

    def move(moves, board_id=board["id"]):
        return client.put(f"/whiteboard/boards/{board_id}/nodes/move-many", json={"moves": moves})

    def events():
        session.expire_all()
        return [a for a in session.scalars(select(AuditLog).order_by(AuditLog.id)) if a.entity_type == "whiteboard_object" and a.action == "edited"]

    return client, board, node, move, events


def test_an_empty_batch_is_an_empty_answer_and_records_nothing(rig):
    _, _, _, move, events = rig
    before = len(events())
    res = move([])
    assert res.status_code == 200 and res.json() == [] and len(events()) == before


def test_a_board_that_does_not_exist_is_refused(rig):
    _, _, _, move, _ = rig
    assert move([], board_id=99999).status_code == 404


def test_x_alone_leaves_y_and_the_parent_alone_and_answers_in_request_order(rig):
    _, _, node, move, _ = rig
    root = node(text="r")
    a, b = node(root["id"]), node(root["id"])
    first = move([{"id": a["id"], "x": 1.0, "y": 2.0}, {"id": b["id"], "x": 3.0, "y": 4.0}]).json()
    got = move([{"id": b["id"], "x": 50.0}, {"id": a["id"], "y": 60.0}]).json()
    assert [n["id"] for n in got] == [b["id"], a["id"]]
    assert (got[0]["x"], got[0]["y"], got[0]["parent_id"]) == (50.0, 4.0, root["id"])
    assert (got[1]["x"], got[1]["y"], got[1]["parent_id"]) == (1.0, 60.0, root["id"])
    assert first[0]["x"] == 1.0


def test_reparent_with_no_parent_promotes_to_a_root_and_without_the_flag_parent_is_ignored(rig):
    _, _, node, move, _ = rig
    root = node(text="r")
    kid = node(root["id"])
    other = node(root["id"])
    assert move([{"id": kid["id"], "parent_id": other["id"]}]).json()[0]["parent_id"] == root["id"]
    assert move([{"id": kid["id"], "reparent": True, "parent_id": None}]).json()[0]["parent_id"] is None


def test_a_node_cannot_be_its_own_parent_and_a_parent_must_be_on_the_board(rig):
    _, _, node, move, _ = rig
    root = node(text="r")
    own = move([{"id": root["id"], "reparent": True, "parent_id": root["id"]}])
    assert (own.status_code, own.json()["detail"]) == (422, "A node can't be its own parent.")
    gone = move([{"id": root["id"], "reparent": True, "parent_id": 99999}])
    assert (gone.status_code, gone.json()["detail"]) == (404, "That node is not on this board.")


def test_an_unknown_node_is_a_404_and_a_repeat_is_a_422_naming_it(rig):
    _, _, node, move, _ = rig
    root = node(text="r")
    assert move([{"id": 99999, "x": 1.0}]).status_code == 404
    twice = move([{"id": root["id"], "x": 1.0}, {"id": root["id"], "x": 2.0}])
    assert twice.status_code == 422 and f"Node {root['id']} is in this batch twice" in twice.json()["detail"]


def test_a_ring_names_the_node_and_writes_nothing(rig):
    _, _, node, move, events = rig
    root = node(text="r")
    kid = node(root["id"])
    before = len(events())
    res = move([{"id": root["id"], "reparent": True, "parent_id": kid["id"]}, {"id": kid["id"], "x": 7.0}])
    assert res.status_code == 422
    assert res.json()["detail"] == f"That would make node {root['id']} a descendant of itself. Move the branch out first."
    assert len(events()) == before


def test_a_batch_records_one_event_with_every_before_and_after(rig):
    _, board, node, move, events = rig
    root = node(text="r")
    a, b = node(root["id"]), node(root["id"])
    before = len(events())
    move([{"id": a["id"], "x": 11.0}, {"id": b["id"], "x": 22.0}])
    new = events()[before:]
    assert len(new) == 1
    event = new[0]
    assert event.entity_id == a["id"] and event.detail == f"moved 2 nodes on map {board['id']}"
    assert [s["x"] for s in event.payload["after"]] == [11.0, 22.0]
    assert [s["x"] for s in event.payload["before"]] != [11.0, 22.0]


def test_a_single_node_event_says_where_it_went(rig):
    _, _, node, move, events = rig
    root = node(text="r")
    kid = node(root["id"])
    other = node(root["id"])
    before = len(events())
    move([{"id": kid["id"], "reparent": True, "parent_id": other["id"]}])
    assert events()[before].detail == f"moved under {other['id']}"
    move([{"id": kid["id"], "reparent": True, "parent_id": None}])
    assert events()[before + 1].detail == "moved to a root"
