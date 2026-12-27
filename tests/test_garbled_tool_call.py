"""A model server that could not parse the model's own tool call (L-chat-925).

llama-server answers 500 "Failed to parse tool call arguments as JSON" when a
small model writes broken JSON. The server is up: saying it "could not be
reached" sends the person to the wrong fix. Seen on Qwen2.5-3B, 2026-12-27.
"""

from __future__ import annotations

import json

import pytest

from tessellate.ai import openai_client
from tessellate.ai.provider import SaidError

BODY = {"error": {"code": 500, "message": "Failed to parse tool call arguments as JSON: parse error"}}


class _Response:
    def __init__(self, status: int, lines: list[str] | None = None):
        self.status_code = status
        self.text = json.dumps(BODY) if status >= 400 else ""
        self.lines = lines or []

    def raise_for_status(self):
        if self.status_code >= 400:
            raise openai_client.requests.HTTPError(f"{self.status_code} Server Error", response=self)

    def iter_lines(self):
        return iter(line.encode() for line in self.lines)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _ask(monkeypatch, response) -> tuple[SaidError, int]:
    client = openai_client.OpenAICompatClient(base_url="http://127.0.0.1:9/v1")
    sent = []
    monkeypatch.setattr(client, "_post", lambda payload, stream: sent.append(1) or response)
    with pytest.raises(SaidError) as caught:
        list(client.chat_tools_stream("m", [{"role": "user", "content": "tag it"}], [{"type": "function", "function": {"name": "tag_note"}}]))
    return caught.value, len(sent)


@pytest.mark.parametrize(
    "response",
    [_Response(500), _Response(200, [f"data: {json.dumps(BODY)}"])],
    ids=["refused", "mid-stream"],
)
def test_a_broken_tool_call_is_said_as_one(monkeypatch, response):
    error, asked = _ask(monkeypatch, response)
    assert error.line == openai_client.GARBLED_CALL_LINE
    assert "reach" not in error.line
    assert asked <= 2


def test_a_skill_step_says_why_the_model_failed():
    from tessellate.ai import skill_runner

    seen = skill_runner._Seen(changes_before=0)
    run = skill_runner._RunState.__new__(skill_runner._RunState)
    skill_runner._note_event(seen, run, {"type": "answer", "delta": "x", "offline": True, "why": openai_client.GARBLED_CALL_LINE})
    assert skill_runner._stop_reason(run, seen, "x")[1] == openai_client.GARBLED_CALL_LINE


def test_the_study_plan_may_not_skip_its_first_reminder():
    from tessellate.ai import skills

    plan = next(s for s in skills.BUILTIN_SKILLS if s["name"] == "Create a study plan")
    step = next(s for s in plan["steps"] if "set_reminder" in s["tools"])
    assert step["expects"] == "tool_called"


def test_a_guessed_note_id_is_answered_with_real_ones(app_state, fake_embeddings):
    from tessellate.ai.tools import _common
    from tessellate.core import deps
    from tessellate.entry import manager

    with deps.get_db().session() as session:
        kept = manager.create_entry(session, "Offsite venue options", "Work", []).id
        hidden = manager.create_entry(session, "secret", "Work", [])
        hidden.is_private = True
        session.commit()
        with pytest.raises(_common.ToolError) as caught:
            _common._require_note(session, {"note_id": 99})
    said = str(caught.value)
    assert said.startswith("No note with id 99") and f"ids {kept};" in said
