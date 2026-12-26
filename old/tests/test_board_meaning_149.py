"""search_whiteboard finds a text box by meaning when no word matches (L-whiteboard-149).

A fake embedding service stands in for the model (CLAUDE.md section 4: real inference is unverified):
vectors are one-hot on a topic, so "zebra quartz" sits beside "ship day to-do" and away from
"lunch order". Not run against a real model."""

import json

import numpy as np
import pytest

from tessellate.ai import board_meaning, tools
from tessellate.core import deps
from tessellate.core.database import Entry, WhiteboardObject

TOPIC = {"zebra quartz": 0, "ship day to-do": 0, "lunch order": 1}


class FakeEmbeddings:
    def __init__(self, ready=True):
        self.ready, self.calls = ready, 0

    def is_ready(self):
        return self.ready

    def backend_id(self):
        return "fake"

    def embed_many(self, texts):
        self.calls += len(texts)
        out = []
        for text in texts:
            v = np.zeros(4, dtype="float32")
            v[TOPIC.get(text, 3)] = 1.0
            out.append(v)
        return out


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    board_meaning._cache.clear()
    from tessellate.search import search_manager

    monkeypatch.setattr(search_manager, "query_vector", lambda emb, q: emb.embed_many([q])[0])
    monkeypatch.setattr(search_manager, "configured_thresholds", lambda: (0.5, 1.0))


def _board(session):
    board = Entry(content="# Ops", is_board=True)
    session.add(board)
    session.flush()
    for text in ("ship day to-do", "lunch order"):
        session.add(WhiteboardObject(board_id=board.id, kind="text", x=0, y=0, width=100, height=40, z=1, data=json.dumps({"content": text})))
    session.commit()
    return board


def test_a_box_is_found_by_meaning_when_no_word_matches(session, monkeypatch):
    board = _board(session)
    fake = FakeEmbeddings()
    monkeypatch.setattr(deps, "get_embeddings", lambda: fake)
    got = tools.TOOLS["search_whiteboard"].handler(session, {"query": "zebra quartz"})
    assert [m["text"] for m in got["matches"]] == ["ship day to-do"] and fake.calls > 0, "found by the vectors, not by words"
    assert got["matches"][0]["board_id"] == board.id


def test_a_box_is_embedded_once(session, monkeypatch):
    _board(session)
    fake = FakeEmbeddings()
    monkeypatch.setattr(deps, "get_embeddings", lambda: fake)
    tools.TOOLS["search_whiteboard"].handler(session, {"query": "zebra quartz"})
    first = fake.calls
    tools.TOOLS["search_whiteboard"].handler(session, {"query": "zebra quartz"})
    assert fake.calls - first == 0 or fake.calls - first == 1, "only the question may be embedded again"


def test_no_ready_model_means_no_matches(session, monkeypatch):
    _board(session)
    monkeypatch.setattr(deps, "get_embeddings", lambda: FakeEmbeddings(ready=False))
    assert tools.TOOLS["search_whiteboard"].handler(session, {"query": "zebra quartz"})["total_matching"] == 0


def test_words_still_win_over_meaning(session, monkeypatch):
    _board(session)
    fake = FakeEmbeddings()
    monkeypatch.setattr(deps, "get_embeddings", lambda: fake)
    got = tools.TOOLS["search_whiteboard"].handler(session, {"query": "lunch"})
    assert [m["text"] for m in got["matches"]] == ["lunch order"] and fake.calls == 0
