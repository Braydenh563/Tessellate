"""Perf audit 2026-12-12, board rows (L-general-491 to 497): each test names the cost it keeps out."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tessellate.core import deps


@pytest.fixture()
def board_client(app_state):
    from tessellate.api.app import create_app
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    return TestClient(create_app())


def test_a_board_object_goes_out_without_its_unset_fields(board_client):
    # L-general-491: ~115 explicit nulls per object made a 300-card board 578 KB.
    made = board_client.post(
        "/whiteboard/objects",
        json={"kind": "text", "data": {"content": "Card"}, "x": 1, "y": 2, "width": 240, "height": 80},
    )
    assert made.status_code == 201, made.text
    assert made.json()["data"] == {"content": "Card"}
    obj = board_client.get("/whiteboard/").json()["objects"][0]
    assert obj["data"] == {"content": "Card"}
    # The row's own columns stay, null included: the client reads `group_id === null`.
    assert obj["group_id"] is None and obj["parent_id"] is None


def test_a_moved_object_is_saved_by_its_place_alone(board_client):
    # L-general-492: a 300-card nudge sent every card's data again (654 KB).
    made = board_client.post(
        "/whiteboard/objects",
        json={"kind": "text", "data": {"content": "Card", "color": "#ffcc00"}, "x": 1, "y": 2, "width": 240, "height": 80},
    ).json()
    other = board_client.post(
        "/whiteboard/objects", json={"kind": "text", "data": {"content": "Two"}, "x": 5, "y": 5, "width": 240, "height": 80}
    ).json()
    place = {"id": made["id"], "x": 41, "y": 2, "z": 0, "width": 240, "height": 80, "rotation": None, "group_id": None}
    both = {"places": [place, {**place, "id": other["id"], "x": 45, "y": 5}]}
    assert board_client.put("/whiteboard/items/save-many", json=both).json() == {"saved": 2}
    by_id = {o["id"]: o for o in board_client.get("/whiteboard/").json()["objects"]}
    assert by_id[made["id"]]["x"] == 41 and by_id[made["id"]]["data"] == {"content": "Card", "color": "#ffcc00"}
    assert by_id[other["id"]]["x"] == 45 and by_id[other["id"]]["data"] == {"content": "Two"}
    # An id named as a whole object and as a place is still one item saved twice.
    twice = {"objects": [{**made, "x": 50}], "places": [place]}
    assert board_client.put("/whiteboard/items/save-many", json=twice).status_code == 422
    assert board_client.put("/whiteboard/items/save-many", json={"places": [{**place, "id": 999999}]}).status_code == 404


def test_the_client_sends_unchanged_objects_as_places():
    from tests._app_js import frontend_text

    js = frontend_text("whiteboard-items.js")
    batch = js[js.index("async function wbSaveManyBatch(") : js.index("function wbSaveRow(")]
    assert "places: []" in batch and "wbSaveManyBatch.sent?.get(item) === text" in batch
    assert "delete row.data" in batch
    assert "wbSaveMany.mark(res.objects)" in frontend_text("whiteboard-boards.js")
