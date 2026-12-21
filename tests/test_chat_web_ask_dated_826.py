"""L-chat-826, the second ask: "Google who won the most recent Formula 1 race" through
the real `/chat/stream` on a small OpenAI-compatible model (fake transport).

"most recent" reads as a date window of the notes (meta `dated`); that is only
the notes' own retrieval. A turn that asks for the web outright still reaches the
agent, whose first round is a required web_search, never an answer from the
window. A question about the notes' own recency is unchanged."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from tessellate.core import deps
from tessellate.entry import manager
from tests.fakes_http import FakeResponse, sse


@pytest.fixture()
def small_model(app_state, fake_embeddings, openai_client, capture_post, monkeypatch, session):
    from tessellate.api.app import create_app

    name = "qwen2.5-1.5b-instruct"
    monkeypatch.setattr(type(openai_client), "is_running", lambda self: True)
    monkeypatch.setattr(type(openai_client), "model_names", lambda self, *a, **k: [name], raising=False)
    deps.override_ai(ollama=openai_client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("chat_model", name)
    config.set_preference("web_search_enabled", True)
    manager.create_entry(session, "# Gym\n\nLegs on Monday.")
    session.commit()
    return TestClient(create_app()), capture_post


def _turn(client, capture_post, question):
    capture_post.sent.clear()
    capture_post.queue.clear()
    capture_post.queue.extend(FakeResponse(lines=sse({"choices": [{"delta": {"content": "Hi."}}]})) for _ in range(4))
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return events, capture_post.sent


def test_a_web_ask_with_most_recent_reaches_the_agent_and_requires_the_web(small_model):
    client, capture_post = small_model
    events, sent = _turn(client, capture_post, "Google who won the most recent Formula 1 race")
    assert sent, "a model round ran"
    first = sent[0]["json"]
    assert first.get("tool_choice") == "required"
    assert "web_search" in {t["function"]["name"] for t in first["tools"]}
    assert any(e["type"] == "stats" for e in events), "the agent ran"


def test_an_own_notes_recency_question_is_still_the_notes(small_model):
    client, capture_post = small_model
    events, sent = _turn(client, capture_post, "What did I write most recently?")
    assert [e for e in events if e["type"] == "meta"][0]["search_mode"] == "recent"
    assert all(s["json"].get("tool_choice") != "required" for s in sent)
