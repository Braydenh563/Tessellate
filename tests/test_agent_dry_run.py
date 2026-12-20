"""L-chat-841: "dry run: <ask>" makes the agent describe its writes and run none of them."""

from __future__ import annotations

from tessellate.ai.tools.tool_dry import dry_run_result
from tessellate.api import chat_agent


def test_the_lead_is_recognised_and_stripped():
    m = chat_agent._DRY_RUN_LEAD.match("Dry run: add a note called Milk")
    assert m and "Dry run: add a note called Milk"[m.end():] == "add a note called Milk"
    assert chat_agent._DRY_RUN_LEAD.match("dry-run:rename it")
    assert not chat_agent._DRY_RUN_LEAD.match("what is a dry run")


def test_a_dry_write_says_nothing_changed():
    result = dry_run_result("create_note", {"title": "Milk", "__context_tokens__": 5})
    assert result["dry_run"] and "NOT run" in result["note"] and "__context" not in result["note"]


def test_the_agent_loop_skips_the_handler_in_a_dry_run():
    from tests._help_text import agent_text

    src = agent_text()
    assert "elif state.dry_run and name in tools.WRITE_TOOLS" in src


def test_a_dry_turn_runs_no_write_handler_and_the_event_says_so(monkeypatch, app_state):
    from tessellate.ai import agent
    from tests.test_agent_recovery import _FakeModels, _FakeOllama, _Session

    ran = []
    monkeypatch.setattr(agent.tools, "ollama_tools", lambda allowed=None: [])
    monkeypatch.setattr(agent.tools, "execute_tool", lambda s, n, a, **k: ran.append(n) or {"ok": True})
    call = {"name": "create_note", "arguments": {"title": "Milk", "content": "x"}}
    fake = _FakeOllama([[call], []])
    events = list(agent.run_agent(_Session(), "q", [], _FakeModels(), fake, dry_run=True))
    assert ran == []
    tool = [e for e in events if e.get("type") == "tool"]
    assert tool and tool[0]["wrote"] is False and tool[0]["label"] == "Would run create_note"
