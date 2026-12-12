"""L-chat-511: a parked call is not a completed call. With delete_note waiting
on its card, "I have deleted the pancake note for you." was shown above the
Allow card and saved; the note still existed."""

from __future__ import annotations

import pytest

from tessellate.ai import act_registry, agent
from tessellate.ai.agent_policy import unsupported_claims, waiting_claims
from tests.test_agent_recovery import _FakeModels, _Session


class _Says:
    """A scripted model: round one calls, round two answers in words."""

    def __init__(self, calls, answer):
        self.rounds = [(calls, ""), ([], answer)]

    def chat_tools_stream(self, model, messages, offered, mode=None):
        calls, said = self.rounds.pop(0) if self.rounds else ([], "")
        if said:
            yield {"content_delta": said}
        yield {"final": {"content": said, "tool_calls": calls, "raw_tool_calls": calls, "streamed": bool(said)}}


def test_a_claim_about_a_parked_tool_is_waiting_not_done():
    said = "I have deleted the pancake note for you."
    assert unsupported_claims(said, set())
    assert waiting_claims(said, {"delete_note"}) == unsupported_claims(said, set())
    assert waiting_claims(said, set()) == []


def _turn(monkeypatch, calls, answer):
    #: The registry's "delete all" card reads the notebook; this turn has none.
    monkeypatch.setattr(act_registry, "proposer", None)
    monkeypatch.setattr(agent.tools, "ollama_tools", lambda allowed=None: [])
    monkeypatch.setattr(agent.tools, "execute_tool", lambda *a, **k: pytest.fail("a parked call ran"))
    monkeypatch.setattr(agent.tools, "confirm_label", lambda name, args, session=None: "Move “Pancakes” to the recycle bin")
    return list(agent.run_agent(_Session(), "delete my pancake note", [], _FakeModels(), _Says(calls, answer)))


def test_the_answer_says_it_is_waiting_while_the_card_is_pending(monkeypatch, app_state):
    events = _turn(monkeypatch, [{"name": "delete_note", "arguments": {"note_id": 4}}], "I have deleted the pancake note for you.")
    assert [e for e in events if e.get("type") == "confirm"]
    final = [e for e in events if e.get("type") == "answer_final"]
    assert final and final[-1]["text"] == "Waiting for you to allow: Move “Pancakes” to the recycle bin."
    assert not any("Heads up" in str(e.get("delta", "")) for e in events)


def test_a_parked_tool_is_not_listed_as_written(monkeypatch, app_state):
    events = _turn(monkeypatch, [{"name": "delete_note", "arguments": {"note_id": 4}}], "It is waiting for you.")
    assert not [e for e in events if e.get("type") == "answer_final"]
    for event in events:
        assert "delete_note" not in (event.get("wrote") or [])
