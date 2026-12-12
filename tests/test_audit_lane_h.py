"""Audit lane H (2026-12-12): rows from the Harness and AI deep audits."""

from __future__ import annotations

from types import SimpleNamespace

from tessellate.ai import agent
from tessellate.ai.agent_turn import _TurnState


def _plan():
    return SimpleNamespace(permitted=None, barred=set(), messages=[], budget=SimpleNamespace(tool_result_chars=100_000), window=8192, agent_model="m")


def _dispatch(session, state, call):
    events: list[dict] = []
    gen = agent._dispatch_call(session, _plan(), state, call, None)
    while True:
        try:
            events.append(next(gen))
        except StopIteration:
            return events


def test_web_search_the_turn_did_not_ask_for_waits_for_the_person(session, monkeypatch):
    """L-chat-527: a follow-up that never says "web" sends no words out until the person allows it."""
    sent: list[str] = []
    monkeypatch.setattr(agent.tools, "execute_tool", lambda *a, **k: sent.append("ran") or {"results": []})
    state = _TurnState(messages=[], offered=[], asked="what about Zotero", why="what about Zotero")
    events = _dispatch(session, state, {"name": "web_search", "arguments": {"query": "Zotero"}})
    assert [e["type"] for e in events] == ["confirm"] and events[0]["outbound"] is True
    assert sent == [] and state.parked == {"web_search": 1}


def test_web_search_the_turn_asked_for_runs_without_a_card(session, monkeypatch):
    monkeypatch.setattr(agent.tools, "execute_tool", lambda *a, **k: {"results": []})
    state = _TurnState(messages=[], offered=[], asked="search the web for Zotero", why="search the web for Zotero")
    events = _dispatch(session, state, {"name": "web_search", "arguments": {"query": "Zotero"}})
    assert "confirm" not in [e["type"] for e in events] and state.parked == {}
