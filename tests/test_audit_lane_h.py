"""Audit lane H (2026-12-12): rows from the Harness and AI deep audits."""

from __future__ import annotations

import threading
from types import SimpleNamespace

from tessellate.ai import agent, bench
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
    """L-chat-527: a question that carries on from the last and never says "web" sends no words out until the person allows it."""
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


def _sent_chars(messages: list[dict]) -> int:
    from tessellate.ai import context

    return sum(context.weighted_len(str(m.get("content") or "")) for m in messages)


def test_forty_long_turns_fit_the_window_with_the_rules_kept(ai_client, fake_ollama):
    """L-chat-513: the audit's 40 turns of 19k characters at an 8,192-token window (33,174 sent before)."""
    import json

    from tessellate.ai import context

    fake_ollama.context_tokens = 8192
    fake_ollama.librarian_reply = "Done."
    long = "word " * 3800
    history = [{"question": f"q{i} {long}", "answer": f"a{i} {long}"} for i in range(40)]
    with ai_client.stream("POST", "/chat/stream", json={"question": "use your tools to look over my notebook", "history": history}) as r:
        events = [json.loads(line) for line in r.iter_lines() if line.strip()]
    sent = fake_ollama.tool_rounds[0]
    budget = context.plan(8192, len(sent[0]["content"]))
    assert _sent_chars(sent) + budget.tool_schema_chars <= 8192 * context.CHARS_PER_TOKEN - budget.output_reserve_chars
    assert sent[0]["role"] == "system" and "My request: use your tools" in sent[-1]["content"]
    assert any(e["type"] == "stats" for e in events)


def test_a_question_longer_than_the_window_loses_its_middle_and_says_so():
    from tessellate.ai import context

    budget = context.plan(8192, 1000)
    question = "START " + "x" * 40_000 + " END: what is it?"
    messages = [{"role": "system", "content": "rules"}, {"role": "user", "content": "h"}, {"role": "assistant", "content": "a"}, {"role": "user", "content": question}]
    kept, clipped = context.fit_request(messages, 7000, budget)
    assert len(kept) == 2 and kept[0]["content"] == "rules"
    assert kept[-1]["content"].startswith("START") and kept[-1]["content"].endswith("END: what is it?")
    assert context.CLIPPED_MARK in kept[-1]["content"] and clipped > 0
    assert _sent_chars(kept) + 7000 <= 8192 * context.CHARS_PER_TOKEN - budget.output_reserve_chars


def test_the_reply_says_when_the_message_lost_its_middle():
    from tests._app_js import frontend_text

    kit, after = frontend_text("reply-kit.js"), frontend_text("chat-turn-after.js")
    assert "so its middle was left out." in kit and "clipped: t.stats?.composition?.question_clipped" in after


def test_a_save_does_not_wait_out_a_slow_model(ai_client, fake_ollama, monkeypatch):
    """L-chat-515: POST /entries took 15.1 s with a 25 s model; the save now waits the short foreground wait only,
    stores the note as a stand-in, and the model's answer refiles it when it lands."""
    import threading

    from tessellate.entry import capture

    monkeypatch.setattr(capture, "FOREGROUND_FILING_SECONDS", 0.3)
    release = threading.Event()
    real_chat = fake_ollama.chat

    answered = []

    def slow_chat(model, messages, mode=None):
        release.wait(10)  # held, not slept (L-general-70)
        answered.append(model)
        return real_chat(model, messages, mode)

    monkeypatch.setattr(fake_ollama, "chat", slow_chat)
    made = ai_client.post("/entries", json={"content": "a recipe for lentil soup with cumin"})
    #: The save returned while the model was still held: counted on the fake, not a wall-clock budget (tests/test_fixed_clock_lint.py).
    returned_first = not answered
    release.set()
    assert made.status_code == 201 and returned_first, answered
    assert ai_client.get(f"/entries/{made.json()['id']}/filing").json()["filing_state"] in ("standin", "auto")


# --- L-chat-518: the model bench's Stop -------------------------------------


def test_a_bench_stopped_mid_call_shows_the_model_as_stopped_not_as_a_score(session):
    from tests.test_bench_spec import ScriptedModel, _seed

    _seed(session)
    stop = threading.Event()

    class CutModel(ScriptedModel):
        def chat(self, model, messages, mode=None):  # noqa: ANN001
            if self.calls == 2:
                # Stop pressed while the call is in flight: the request is cut.
                stop.set()
                raise ConnectionError("cancelled")
            return super().chat(model, messages, mode)

    report = bench.run(session, CutModel(), ["slow"], size=8, stop=stop)
    assert report["stopped"] == "stopped"
    (row,) = report["models"]
    assert row["stopped"] is True and row["score"] is None
    assert row["errors"] == 0, "the cut request is not a failed task"


def test_the_bench_is_one_stoppable_row_whose_stop_reaches_the_call(ai_client, monkeypatch):
    from tessellate.api import routes_activity, routes_bench, routes_tasks
    from tessellate.core import activity, deps
    from tests.test_bench_spec import ScriptedModel

    seen = {}

    class Watched(ScriptedModel):
        def chat(self, model, messages, mode=None):  # noqa: ANN001
            if not seen:
                rows = [r for r in routes_activity.activity_rows() if "bench" in r["kind"]]
                seen["rows"] = rows
                seen["event"] = activity.current_stop_event()
                activity.stop(rows[0]["id"])
            return super().chat(model, messages, mode)

    from tests.test_bench_spec import _seed

    db_session = deps.get_db().session()
    _seed(db_session)
    db_session.close()
    monkeypatch.setattr(deps, "get_ollama", lambda: Watched())
    routes_bench._stop.clear()
    routes_bench._run(["slow"], 8, 600)
    assert len(seen["rows"]) == 1, seen["rows"]
    assert seen["rows"][0]["stoppable"] is True
    assert seen["event"] is routes_bench._stop, "Stop must reach the request in flight"
    assert routes_bench._stop.is_set()
    pool = [{"kind": "job-bench", "queued": False}, {"kind": "job-bench", "queued": True}]
    monkeypatch.setattr(routes_tasks.bgpool, "pending", lambda: pool)
    monkeypatch.setattr(routes_tasks.bgpool, "readings", list)
    assert [r["queued"] for r in routes_tasks._pool_rows() if r["kind"] == "job-bench"] == [True]


def test_a_stopped_model_row_says_stopped_not_zero_percent():
    from tests._app_js import frontend_text

    assert 'row.stopped ? "Stopped before it finished, so no score."' in frontend_text("model-bench.js")


# --- L-chat-522: repeats fold into one history row -------------------------


def test_repeats_fold_into_one_row_even_with_other_runs_between(monkeypatch):
    from tessellate.core import jobruns

    monkeypatch.setattr(jobruns, "_persist", lambda *a, **k: None)
    jobruns.clear_finished()
    now = [1000.0]
    monkeypatch.setattr(jobruns.time, "time", lambda: now[0])
    for title in ("Warming up: the search model", "AI request to llama3.2", "Warming up: the search model",
                  "AI request to llama3.2", "Warming up: the search model"):
        run = jobruns.Run("warm" if title.startswith("Warming") else "ai-call", None, title=title)
        run.start()
        run.finish()
        now[0] += 5
    rows = jobruns.finished()
    assert [(r["title"], r["count"]) for r in rows] == [
        ("Warming up: the search model", 3), ("AI request to llama3.2", 2),
    ]
    jobruns.clear_finished()


# --- L-chat-528: Guide reaches the topic a control's own name points at ------

GUIDE_MISSES = [
    ("what is the Why trail", "Why this answer"),
    ("what is search sensitivity", "Search index"),
]


def test_the_audits_guide_misses_reach_their_topic_first():
    from tessellate.ai import help_chat

    got = [(q, (help_chat.offline_answer(q).get("sources") or [""])[0]) for q, _ in GUIDE_MISSES]
    assert got == [(q, want) for q, want in GUIDE_MISSES]


def test_read_url_with_a_query_the_person_did_not_type_waits_for_a_card(session, monkeypatch):
    """L-general-2204."""
    monkeypatch.setattr(agent.tools, "execute_tool", lambda *a, **k: {"text": ""})
    state = _TurnState(messages=[], offered=[], asked="read example.com", why="read example.com")
    events = _dispatch(session, state, {"name": "read_url", "arguments": {"url": "https://example.com/p?q=my+private+words"}})
    assert [e["type"] for e in events] == ["confirm"]
    typed = _TurnState(messages=[], offered=[], asked="read https://example.com/p?q=a", why="read https://example.com/p?q=a")
    events = _dispatch(session, typed, {"name": "read_url", "arguments": {"url": "https://example.com/p?q=a"}})
    assert "confirm" not in [e["type"] for e in events]
