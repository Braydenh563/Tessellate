"""Stop ends the answer and keeps what was written (L-chat-3659).

Stop closes the model's connection, which reached the turn as a model that
died: the answer composed from the notes replaced the words on screen, and a
message of two asks went on to its second.
"""

from __future__ import annotations

import json

import pytest

from tessellate.ai.ollama_client import OllamaError
from tessellate.core import activity, deps


class _StoppedMidway:
    """Writes `words`, is stopped from Activity, and dies as a cut connection does."""

    def __init__(self, fake, words):
        self._fake, self._words = fake, words
        self.calls = 0

    def __getattr__(self, name):
        return getattr(self._fake, name)

    def _cut(self):
        self.calls += 1
        yield from self._words
        activity.stop_kind("generation")
        raise OllamaError("The model call was stopped.")

    def chat_stream(self, model, messages, mode=None, **_):  # noqa: ANN001, ARG002
        yield from ({"content_delta": w} for w in self._cut())

    def chat_tools_stream(self, model, messages, tools, mode=None, **_):  # noqa: ANN001, ARG002
        yield from ({"content_delta": w} for w in self._cut())


def _turn(client, **body) -> list[dict]:
    with client.stream("POST", "/chat/stream", json=body) as response:
        return [e for e in map(json.loads, filter(str.strip, response.iter_lines())) if e.get("type") != "waiting"]


@pytest.mark.parametrize("words", [["Pottery is ", "on Thursdays"], []], ids=["mid-answer", "before a word"])
@pytest.mark.parametrize("agent", [False, True], ids=["ask", "agent"])
def test_nothing_is_written_after_stop(ai_client, fake_ollama, monkeypatch, words, agent):
    ai_client.post("/entries", json={"content": "Pottery class is on Thursdays at the hall by the river."})
    model = _StoppedMidway(fake_ollama, words)
    monkeypatch.setattr(deps, "get_ollama", lambda: model)
    monkeypatch.setattr(deps, "_ollama", model, raising=False)
    events = _turn(ai_client, question="tell me about my pottery class", use_tools=agent)
    assert model.calls == 1
    assert "".join(e["delta"] for e in events if e["type"] == "answer") == "".join(words)
    assert not [e for e in events if e["type"] == "answer_final"]
    assert events[-1] == {"type": "done", "stopped": True}


def test_stop_ends_every_part_of_a_message_of_two_asks(ai_client, fake_ollama, monkeypatch):
    from tessellate.api import chat_service_parts as parts

    ran = []

    def turn(part, _earlier):
        ran.append(part)
        yield json.dumps({"type": "answer", "delta": "Half"}) + "\n"
        yield activity.STOPPED_DONE

    events = list(parts.stream([("a?", "a?"), ("b?", "b?")], turn))
    assert ran == ["a?"]
    assert events[-1] == {"type": "done", "stopped": True}
    assert "I found nothing" not in str(events)
