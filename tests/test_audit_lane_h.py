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


def _followups_in_hand(turn: dict):
    import json
    import re
    import shutil
    import subprocess

    import pytest

    if not shutil.which("node"):
        pytest.skip("needs node")
    from tests._app_js import frontend_text

    body = re.search(r"function followupsInHand\(t\) \{.*?: null;\s*\}", frontend_text("chat-turn-after.js"), re.S).group(0)
    run = subprocess.run(["node", "-e", f"{body}\nconsole.log(JSON.stringify(followupsInHand({json.dumps(turn)})))"], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def test_a_model_answer_takes_next_questions_from_its_own_turn_not_a_second_call():
    """L-chat-551: decision 21, next questions need no model; null is the one case that asks the model."""
    assert _followups_in_hand({"meta": {}, "composedNext": [], "previewNext": ["What else about beans?"]}) == ["What else about beans?"]
    assert _followups_in_hand({"meta": {}, "composedNext": [], "previewNext": [], "stats": {"composition": {"fallback": True}}}) == []
    assert _followups_in_hand({"meta": {"composed": True}, "composedNext": ["A?"]}) == ["A?"]
    assert _followups_in_hand({"meta": {}, "composedNext": [], "previewNext": []}) is None


def test_ask_takes_the_same_rule():
    from tests._app_js import frontend_text

    js = frontend_text("ask-compose.js")
    assert "stats?.composition?.fallback ? [] : null" in js and "renderAskFollowups(question, answerRaw, askNextInHand(answerMeta, composedNext, answerStats))" in js
