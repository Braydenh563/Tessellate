"""L-chat-511: a parked call is not a completed call. With delete_note waiting
on its card, "I have deleted the pancake note for you." was shown above the
Allow card and saved; the note still existed."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.ai import act_registry, agent, turn_claims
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


@pytest.mark.parametrize("said", ["Done. I have changed it.", "All set, the note now says x.", "I moved it to the bin for you.", "Your note has been amalgamated.", "Deleted the pancakes note."])
def test_no_wording_of_done_stands_alone_above_a_waiting_card(monkeypatch, app_state, said):
    """The check knew a list of verbs; "changed", "moved" and "all set" were not on it."""
    events = _turn(monkeypatch, [{"name": "delete_note", "arguments": {"note_id": 4}}], said)
    final = [e for e in events if e.get("type") == "answer_final"][-1]["text"]
    assert final.startswith("Waiting for you to allow: Move “Pancakes” to the recycle bin.")
    assert "amalgamated" in said or final.endswith("recycle bin.")


def test_what_was_answered_beside_the_waiting_card_is_kept(monkeypatch, app_state):
    events = _turn(monkeypatch, [{"name": "delete_note", "arguments": {"note_id": 4}}], "Pancakes need:\n1. 200 ml of milk.\n2. Two eggs. I have moved the note to the bin.")
    assert [e for e in events if e.get("type") == "answer_final"][-1]["text"].endswith("recycle bin.\n\nPancakes need:\n1. 200 ml of milk.\n2. Two eggs.")


def test_a_parked_tool_is_not_listed_as_written(monkeypatch, app_state):
    events = _turn(monkeypatch, [{"name": "delete_note", "arguments": {"note_id": 4}}], "It is waiting for you.")
    assert not [e for e in events if e.get("type") == "answer_final"]
    for event in events:
        assert "delete_note" not in (event.get("wrote") or [])


@pytest.mark.parametrize("said, kept", [
    ("Those are done.", ""), ("All done.", ""), ("Both have been made.", ""),
    ("I linked it to the soup note.", "I linked it to the soup note."), ("They are both in Recipes.", "They are both in Recipes."),
])
def test_all_of_it_is_not_done_when_part_of_it_waits(said, kept):
    """A link ran and the delete waited: "Those are done." stood under the card (fake transport, 2026-12-22)."""
    state = SimpleNamespace(prose=[], parked={"delete_note": 1}, ran_writes={"link_notes"}, waiting_labels=["Move “Pancakes” to the recycle bin"])
    line = "Waiting for you to allow: Move “Pancakes” to the recycle bin."
    assert turn_claims.waiting_answer(state, said) == ("" if kept else line)
