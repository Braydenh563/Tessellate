"""L-chat-838: past chats are recalled by meaning when their words do not match, in agent mode (the
`search_chat_history` tool) and outside it (the composer's "what did we say about X", `parity_reads`),
through one function. Fake embedding transport: real vectors are unverified."""

from __future__ import annotations

import json

import numpy as np
import pytest

from tessellate.ai import chat_recall, parity_reads
from tessellate.ai import tools as agent_tools
from tessellate.core import deps
from tessellate.core.database import Conversation

TOPIC = {"holiday plans": 0, "Which flights did we pick for Lisbon?": 0, "Lisbon, the 9am TAP flight.": 0}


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
            v[next((i for k, i in TOPIC.items() if k in text), 3)] = 1.0
            out.append(v)
        return out


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    from tessellate.ai import board_meaning
    from tessellate.search import search_manager

    board_meaning._cache.clear()
    monkeypatch.setattr(search_manager, "query_vector", lambda emb, q: emb.embed_many([q])[0])
    monkeypatch.setattr(search_manager, "configured_thresholds", lambda: (0.5, 1.0))


def _chats(session):
    rows = [
        ("Trip", [("Which flights did we pick for Lisbon?", "Lisbon, the 9am TAP flight.")]),
        ("Dinner", [("What shall I cook?", "Maybe a stew.")]),
    ]
    for title, pairs in rows:
        messages = [m for q, a in pairs for m in ({"role": "user", "content": q}, {"role": "assistant", "content": a})]
        session.add(Conversation(title=title, messages=json.dumps(messages)))
    session.commit()


def test_a_chat_is_found_by_meaning_when_no_word_matches(session, monkeypatch):
    _chats(session)
    fake = FakeEmbeddings()
    monkeypatch.setattr(deps, "get_embeddings", lambda: fake)
    got = agent_tools.execute_tool(session, "search_chat_history", {"query": "holiday plans"})
    assert [c["title"] for c in got["conversations"]] == ["Trip"] and fake.calls > 0
    assert got["conversations"][0]["by"] == "meaning"
    assert "TAP" in got["conversations"][0]["excerpts"][1]["text"]


def test_the_composer_path_uses_the_same_recall(session, monkeypatch):
    _chats(session)
    monkeypatch.setattr(deps, "get_embeddings", FakeEmbeddings)
    said = parity_reads._history(session, "about holiday plans")
    assert "Trip" in said and "Dinner" not in said


def test_words_still_win_and_cost_no_embedding(session, monkeypatch):
    _chats(session)
    fake = FakeEmbeddings()
    monkeypatch.setattr(deps, "get_embeddings", lambda: fake)
    got = chat_recall.recall(session, "stew", limit=1)
    assert [c["title"] for c in got] == ["Dinner"] and fake.calls == 0


def test_no_ready_model_leaves_the_keyword_answer(session, monkeypatch):
    _chats(session)
    monkeypatch.setattr(deps, "get_embeddings", lambda: FakeEmbeddings(ready=False))
    assert agent_tools.execute_tool(session, "search_chat_history", {"query": "holiday plans"})["found"] == 0


def test_every_recent_chat_is_read_by_meaning_not_only_the_newest_few(session, monkeypatch):
    """L-chat-1461: the per-question embedding budget cut whole chats (12 exchanges each, so about 17 of the 40 newest were read);
    a chat's opening exchanges now come first across all of them, and only later exchanges are dropped."""
    from tessellate.ai import board_meaning

    _chats(session)  # Trip is the oldest chat, 30 newer ones follow
    for n in range(30):
        messages = [m for i in range(12) for m in ({"role": "user", "content": f"Dinner {n} {i}?"}, {"role": "assistant", "content": "A stew."})]
        session.add(Conversation(title=f"Filler {n}", messages=json.dumps(messages)))
    session.commit()
    assert 31 * chat_recall.EXCHANGES_PER_CHAT > board_meaning.EMBED_PER_QUERY
    monkeypatch.setattr(deps, "get_embeddings", FakeEmbeddings)
    got = chat_recall.recall(session, "holiday plans", limit=3)
    assert "Trip" in [c["title"] for c in got]
