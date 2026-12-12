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
