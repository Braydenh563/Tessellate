"""Source text: the agent loop needs a model to run, so the join of the recall tier to the user message is read from the source (L-chat-845)."""

from __future__ import annotations

from pathlib import Path


def test_the_agent_turn_carries_it_in_the_user_message():
    src = (Path(__file__).resolve().parents[1] / "src/tessellate/ai/agent_turn.py").read_text()
    assert "memory.with_recalled(messages, memory.recalled_for(session, question))" in src
