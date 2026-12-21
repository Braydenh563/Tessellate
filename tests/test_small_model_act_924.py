"""An act sentence stays on the engine path on a tiny or small model (L-chat-924).

'Remind me on Friday' took 110 s on a 1.5B because every act went to the agent whenever a model
was up. On a tiny or small tier the engine's own card shows at once and the model is not called;
a large or unsized model keeps the agent (decision 38). Fake transport, fixed clock.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import deps
from tests._clock import pin_clock

NOW = datetime(2026, 11, 10, 9, 0)
ASK = "Remind me on Friday to call mum"


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _turn(client, fake, model):
    deps.get_config().set_preference("chat_model", model)
    fake.chat_calls.clear()
    fake.tool_rounds.clear()
    with client.stream("POST", "/chat/stream", json={"question": ASK, "use_tools": True, "history": []}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    return events, len(fake.chat_calls) + len(fake.tool_rounds)


@pytest.mark.parametrize("model", ["qwen2.5:1.5b", "qwen2.5:3b", "llama3.2:3b"])
def test_a_tiny_or_small_model_gets_the_engines_card_with_no_model_round(ai_client, fake_ollama, model):
    events, rounds = _turn(ai_client, fake_ollama, model)
    assert any(e.get("type") == "act" for e in events), [e.get("type") for e in events]
    assert rounds == 0


def test_a_large_model_keeps_the_agent(ai_client, fake_ollama):
    _, rounds = _turn(ai_client, fake_ollama, "qwen2.5:14b")
    assert rounds >= 1
