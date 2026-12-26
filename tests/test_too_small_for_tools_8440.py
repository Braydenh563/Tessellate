"""A model too small for tools is not offered them (L-chat-8440). Measured on a 0.5B in Agent mode: 31.7 s and "no notes
match France"; the same question without tools was answered "Paris" in 6.6 s. And no route needs a note to answer a
question anyone could."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import agent_policy
from tessellate.core import deps

SMALLEST, TINY = "qwen2.5:0.5b", "qwen2.5:1.5b"
ASK = "what did I write about the garden beans"


def _use(client, fake, name: str) -> None:
    fake.installed = [{"name": name, "size": 1}]
    deps.get_config().set_preference("chat_model", name)
    assert deps.get_model_manager().chat_model() == name


def _events(client, question: str, **body) -> list[dict]:
    got = client.post("/chat/stream", json={"question": question, "use_tools": True, **body})
    return [json.loads(line) for line in got.text.splitlines() if line.strip()]


@pytest.mark.parametrize(("name", "tools"), [
    ("qwen2.5:0.5b", False), ("qwen3:0.6b", False), ("gemma3:270m", False),
    ("qwen2.5:1.5b", True), ("llama3.2:1b", True), ("qwen2.5-7b-instruct-1m", True), ("qwen3:8b", True), ("llama3.2", True),
])
def test_the_table_says_which_sizes_are_offered_tools(name, tools):
    assert agent_policy.size_tier(name).tools is tools


@pytest.fixture
def offered(ai_client, fake_ollama, monkeypatch):
    ai_client.post("/entries", json={"content": "The garden beans went in beside the fence."})
    seen: list[str] = []
    real = type(fake_ollama).chat_tools_stream

    def spy(self, model, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        seen.append(model)
        yield from real(self, model, *args, **kwargs)

    monkeypatch.setattr(type(fake_ollama), "chat_tools_stream", spy)
    return seen


def test_agent_mode_with_the_smallest_model_answers_plainly_and_says_why(ai_client, fake_ollama, offered):
    _use(ai_client, fake_ollama, SMALLEST)
    events = _events(ai_client, ASK)
    assert offered == [], "no round with tools reached the model"
    notice = [e for e in events if e.get("type") == "unsupported"]
    assert len(notice) == 1 and SMALLEST in notice[0]["message"] and "too small" in notice[0]["message"]
    assert "".join(e.get("delta", "") for e in events if e.get("type") == "answer").strip()


def test_the_next_size_up_still_has_its_tools(ai_client, fake_ollama, offered):
    _use(ai_client, fake_ollama, TINY)
    events = _events(ai_client, ASK)
    assert offered and not [e for e in events if e.get("type") == "unsupported"]


def test_an_act_with_the_smallest_model_still_gets_its_card(ai_client, fake_ollama, offered):
    """The app's own act reader needs no tool call: "remind me" must not turn into a plain question."""
    _use(ai_client, fake_ollama, SMALLEST)
    cards = [e for e in _events(ai_client, "remind me to water the beans tomorrow at 9am") if e.get("type") == "act"]
    assert [s["name"] for s in cards[0]["steps"]] == ["set_reminder"]


@pytest.mark.parametrize("name", [SMALLEST, TINY])
@pytest.mark.parametrize("body", [{"use_tools": True}, {"use_tools": False}, {"use_tools": False, "notes_only": True}])
@pytest.mark.parametrize("question", ["what is the capital of France", "teach me the quadratic equation"])
def test_an_empty_notebook_still_reaches_the_model(ai_client, fake_ollama, name, body, question):
    _use(ai_client, fake_ollama, name)
    said = "".join(e.get("delta", "") for e in _events(ai_client, question, **body) if e.get("type") == "answer")
    plain = ai_client.post("/chat", json={"question": question, **body}).json()["ai_response"]
    for text in (said, plain):
        assert text.strip() and "no notes yet" not in text and "couldn't find" not in text, text
