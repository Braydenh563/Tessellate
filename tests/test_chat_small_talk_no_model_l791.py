"""L-chat-791: a bare hello, thanks or goodbye is answered by the app at once, with a model running too, under any persona."""

from __future__ import annotations

import json

import pytest

from tessellate.core import deps

QUESTIONS = ("hi", "hello", "hey there", "thanks", "thank you", "thanks a lot", "bye", "goodnight", "good morning")


def _ask(client, question: str) -> str:
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        assert response.status_code == 200
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return "".join(e["delta"] for e in events if e["type"] == "answer")


@pytest.mark.parametrize("persona", ("Atlas", "Coach", "Analyst"))
@pytest.mark.parametrize("question", QUESTIONS)
def test_a_bare_hello_costs_no_model_round(ai_client, fake_ollama, question: str, persona: str) -> None:
    deps.get_config().set_preference("active_persona", persona)
    before = len(fake_ollama.chat_calls)
    said = _ask(ai_client, question)
    assert said.strip(), question
    assert len(fake_ollama.chat_calls) == before, (persona, question, said)
