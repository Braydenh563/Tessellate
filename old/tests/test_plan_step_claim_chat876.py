"""A plan step whose work was only claimed is not ticked done (L-chat-876).

The app's own check says "no tool ran, nothing was changed" and the card
ticked the step green beside it.
"""

from __future__ import annotations

from tests.test_agent_plan import _events


def test_a_step_that_only_claimed_its_write_fails(ai_client, fake_ollama, app_state):
    fake_ollama.librarian_reply = "I pinned the note for you."
    fake_ollama.tool_script = []
    events = _events(
        ai_client,
        "ph:compass Tidy my notebook",
        plan={"goal": "Tidy my notebook", "steps": ["Pin the shed note", "Pin the roof note"]},
        use_tools=True,
    )
    states = [e["state"] for e in events if e["type"] == "step" and e["index"] == 0]
    assert "done" not in states, states
