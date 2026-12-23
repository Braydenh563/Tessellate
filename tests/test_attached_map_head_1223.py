"""L-general-3090: an answer from an attached map never quotes the line written for a model."""

from __future__ import annotations

import json

from tests import _seed_r9_1109 as sd
from tests.test_mindmap import _map, _node


def test_the_head_line_is_not_quoted(client, session, monkeypatch):
    sd.fix_clock(monkeypatch)
    board = _map(client, "Flat hunt")
    root = _node(client, board["id"], text="Flats")
    _node(client, board["id"], parent_id=root["id"], text="The apartment on Elm Street costs 900 a month")
    for question in ("how much is the apartment?", "summarise this", "what is on it?"):
        response = client.post("/chat/stream", json={"question": question, "board_ids": [board["id"]], "notes_only": True})
        events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
        said = "".join(e.get("delta") or "" for e in events if e.get("type") == "answer") + "".join(e.get("text") or "" for e in events if e.get("type") == "answer_final")
        assert said, events
        assert "laid out as" not in said and "nodes" not in said, f"{question}: {said}"
