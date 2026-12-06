"""Characterisation of tool_run.execute_tool (complexity seed L-world-class-916): each refusal and failure
shape it hands back, the from_outside flag, the context tokens and the audit row on success."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tessellate.ai.tools import _common, tool_run
from tessellate.ai.tools._common import ToolSpec
from tessellate.core import activity, events
from tessellate.core.database_models_more import AuditLog

_PARAMS = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}


def _install(monkeypatch, handler, name="probe_tool", write=False):
    monkeypatch.setitem(tool_run.TOOLS, name, ToolSpec(name, "d", _PARAMS, handler))
    monkeypatch.setattr(tool_run, "tool_enabled", lambda n: True)
    monkeypatch.setattr(tool_run, "WRITE_TOOLS", frozenset({name}) if write else frozenset())
    return name


def _audit(session):
    return [r for r in session.scalars(select(AuditLog)) if r.entity_type == "chat" and r.action == "ai_tool"]


def test_an_unknown_tool_and_a_disabled_tool(app_state, session, monkeypatch):
    assert tool_run.execute_tool(session, "no_such_tool", {}) == {"error": "Unknown tool 'no_such_tool'"}
    name = _install(monkeypatch, lambda s, a: {"ok": 1})
    monkeypatch.setattr(tool_run, "tool_enabled", lambda n: False)
    assert tool_run.execute_tool(session, name, {"n": 1}) == {
        "error": f"The '{name}' tool is turned off in Settings, Tools it can use"
    }


def test_a_stopped_run_discards_a_write_but_not_a_read(app_state, session, monkeypatch):
    seen = []
    name = _install(monkeypatch, lambda s, a: seen.append(a) or {"ok": 1}, write=True)
    monkeypatch.setattr(activity, "current_stopped", lambda: True)
    assert tool_run.execute_tool(session, name, {"n": 1}) == {
        "error": "You stopped this run before this step ran, so nothing was changed."
    }
    assert seen == []
    monkeypatch.setattr(tool_run, "WRITE_TOOLS", frozenset())
    assert tool_run.execute_tool(session, name, {"n": 1}) == {"ok": 1} and len(seen) == 1


def test_bad_arguments_are_named_and_never_reach_the_handler(app_state, session, monkeypatch):
    seen = []
    name = _install(monkeypatch, lambda s, a: seen.append(a) or {"ok": 1})
    out = tool_run.execute_tool(session, name, {})
    assert out["error"].startswith(f"{name}: missing ") and "Example:" in out["error"] and seen == []


def test_a_failed_precondition_is_the_answer(app_state, session, monkeypatch):
    seen = []
    name = _install(monkeypatch, lambda s, a: seen.append(a) or {"ok": 1})
    monkeypatch.setattr(tool_run.contracts, "precondition", lambda s, n, a: "not allowed now")
    assert tool_run.execute_tool(session, name, {"n": 1}) == {"error": "not allowed now"} and seen == []


def test_a_success_gets_the_context_tokens_and_is_logged(app_state, session, monkeypatch):
    got = {}
    name = _install(monkeypatch, lambda s, a: got.update(args=dict(a)) or {"ok": 1})
    out = tool_run.execute_tool(session, name, {"n": "3"}, context_tokens=99, model="m1")
    assert out == {"ok": 1}
    assert got["args"] == {"n": 3, "__context_tokens__": 99}
    rows = _audit(session)
    assert len(rows) == 1 and rows[0].detail.startswith(f"{name} ")


def test_an_outside_read_marks_the_result_and_a_named_agent_files_the_write(app_state, session, monkeypatch):
    seen = {}

    def handler(s, a):
        _common.outside_seen().get()[0] = True
        seen["agent"] = events.current_agent()
        return {"ok": 1}

    name = _install(monkeypatch, handler)
    assert tool_run.execute_tool(session, name, {"n": 1}, agent="claude-desktop") == {"ok": 1, "from_outside": True}
    assert tool_run.execute_tool(session, name, {"n": 1}) == {"ok": 1, "from_outside": True}
    assert not seen["agent"]


def test_an_outside_flag_on_an_error_result_is_not_added(app_state, session, monkeypatch):
    def handler(s, a):
        _common.outside_seen().get()[0] = True
        return {"error": "nope"}

    name = _install(monkeypatch, handler)
    assert tool_run.execute_tool(session, name, {"n": 1}) == {"error": "nope"}


def test_a_tool_error_is_handed_back_with_its_reason(app_state, session, monkeypatch):
    def handler(s, a):
        raise _common.ToolError("that tag is in use", reason="why")

    name = _install(monkeypatch, handler)
    assert tool_run.execute_tool(session, name, {"n": 1}) == {"error": f"{name}: that tag is in use", "reason": "why"}
    assert _audit(session) == []


@pytest.mark.parametrize("exc", [KeyError("secret"), TypeError("secret"), ValueError("secret")])
def test_an_internal_error_is_described_by_shape_not_text(app_state, session, monkeypatch, exc):
    def handler(s, a):
        raise exc

    name = _install(monkeypatch, handler)
    assert tool_run.execute_tool(session, name, {"n": 1}) == {
        "error": f"{name}: the arguments were missing something or were the wrong type. Re-read the tool's schema and try once more."
    }


def test_any_other_exception_is_a_backstop_result(app_state, session, monkeypatch):
    def handler(s, a):
        raise RuntimeError("secret")

    name = _install(monkeypatch, handler)
    assert tool_run.execute_tool(session, name, {"n": 1}) == {
        "error": f"{name}: something went wrong running this tool. Try a different approach."
    }


def test_a_claim_the_notebook_does_not_show_becomes_an_error(app_state, session, monkeypatch):
    name = _install(monkeypatch, lambda s, a: {"ok": 1})
    monkeypatch.setattr(tool_run.verify, "check", lambda s, n, a, r: "it did not hold")
    assert tool_run.execute_tool(session, name, {"n": 1}) == {"error": "it did not hold"}
    assert _audit(session) == []


def test_a_web_tool_off_names_the_web_search_pane(app_state, session):
    """L-chat-363: the switch for read_url is under Settings, Web search."""
    from tessellate.ai.tools import tool_sets

    assert tool_sets.off_pane("read_url") == "Web search"
    assert tool_sets.off_pane("search_notes") == "Tools it can use"
    error = tool_run.execute_tool(session, "read_url", {"url": "https://example.com"})["error"]
    assert error == "The 'read_url' tool is turned off in Settings, Web search"
