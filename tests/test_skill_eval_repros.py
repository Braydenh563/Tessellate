"""The owner's `pytest -m evals` run against a 3B with an 8k window
(2026-11-29), each failure reproduced through a fake transport.

The real-model evals live in `tests/test_skill_evals.py` and
`tests/test_skills_evals.py`; these say what the app sent, which is what the
fixes changed. Whether a real 3B then succeeds is still the evals' question
(CLAUDE.md section 4).
"""

from __future__ import annotations

import json

import pytest

from tests.test_skill_evals import _client


def _stream(client, skill: str, inputs: dict | None = None) -> list[dict]:
    body = {"question": skill, "skill": skill, "skill_inputs": inputs or {}}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200, response.read()
        return [json.loads(line) for line in response.iter_lines() if line]


@pytest.fixture()
def small_fake(app_state, fake_embeddings):
    """A fake model under small-model mode that records the tools each round
    was offered, beside the messages `FakeOllama` already records."""
    from tessellate.core import deps
    from tests.fakes import FakeOllama

    fake = FakeOllama(running=True)
    fake.offered = []
    play = fake.chat_tools

    def chat_tools(model, messages, tools, mode=None):
        fake.offered.append([t["function"]["name"] for t in tools])
        return play(model, messages, tools, mode)

    fake.chat_tools = chat_tools
    fake.librarian_reply = "Done."
    deps.override_ai(ollama=fake)
    deps.get_config().set_preference("small_model_mode", "on")
    return fake


def test_a_step_names_its_input_not_the_placeholder(small_fake):
    """Logged: "Check whether I already have notes on {{concept}}"."""
    small_fake.calls(("search_notes", {"query": "photosynthesis"}))
    client, _ids = _client([{"id": 1, "content": "Plants turn light into sugar."}])
    events = _stream(client, "Explain a concept", {"concept": "photosynthesis"})
    plan = next(e for e in events if e.get("type") == "plan")
    shown = [*plan["steps"], *(s["text"] for s in plan["step_specs"]), *(e["text"] for e in events if e.get("type") == "step")]
    assert not [text for text in shown if "{{" in text]
    assert "notes on photosynthesis" in plan["steps"][0]
    # The prompt was already filled; this keeps it so.
    sent = [str(m.get("content")) for messages in small_fake.tool_rounds for m in messages]
    assert sent and not [text for text in sent if "{{concept}}" in text]
