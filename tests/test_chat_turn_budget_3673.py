"""A chat turn that uses tools has a skill run's budget, and Stop is read before every call (L-chat-3673).

The stream advances its generator one event at a time, each on a worker thread. Each step used to get its own copy of
the context, so a scope opened inside the generator (the run's budget) was gone on the second event: in the running app
no skill run counted a token or saw Stop before a write, while every test, reading the generator in one thread, passed.
"""

from __future__ import annotations

import asyncio
import json
import threading

import pytest

from tessellate.ai import agent, budget
from tessellate.api import chat_agent
from tessellate.core import stream_steps

ASK = "compare what I wrote about running with what I wrote about plants and work out which one I should do first"
#: What one round's prompt and reply came to at most over seven rounds, 32k window, 12 notes (2026-12-26).
MEASURED_ROUNDS = (2_900, 4_000, 5_100, 6_200, 7_100, 8_200, 9_300)


def _agent(client, question: str = ASK) -> list[dict]:
    reply = client.post("/chat/stream", json={"question": question, "use_tools": True})
    return [json.loads(line) for line in reply.text.splitlines() if line.strip()]


def _searches(count: int) -> list[list[dict]]:
    words = ("running", "plants", "rent", "race", "dal", "garden", "tyres", "books", "paint", "bread", "bike", "soup")
    return [[{"name": "search_notes", "arguments": {"query": word}}] for word in words[:count]]


@pytest.fixture
def agent_client(ai_client, fake_ollama):
    fake_ollama.installed = [{"name": "llama3.1:8b", "size": 1}]
    ai_client.post("/models/chat-model", json={"name": "llama3.1:8b"})
    for text in ("# Running\n\nFive miles on Tuesday.", "# Plants\n\nWater the fern."):
        ai_client.post("/entries", json={"content": text})
    return ai_client


def test_a_scope_opened_in_a_stream_lasts_to_its_last_event():
    ended = []

    def events():
        try:
            with budget.spending(budget.RunBudget()):
                for _ in range(4):
                    yield budget.current() is not None
        finally:
            ended.append(budget.current())

    async def read(most: int) -> list[bool]:
        seen = []
        stream = chat_agent.stop_when_gone(threading.Event(), events())
        async for line in stream:
            seen.append(line)
            if len(seen) == most:
                break
        await stream.aclose()
        return seen

    assert asyncio.run(read(9)) == [True] * 4
    assert asyncio.run(read(2)) == [True] * 2
    assert ended == [None, None], "closed in the context it ran in, whole or stopped"
    assert budget.current() is None


def test_a_turn_over_its_budget_stops_and_says_so_in_chats_words(agent_client, fake_ollama):
    fake_ollama.stats = {**fake_ollama.stats, "prompt_tokens": 70_000}
    fake_ollama.tool_script = _searches(6)
    events = _agent(agent_client)
    limits = [event for event in events if event.get("type") == "limit"]
    assert [event["reason"] for event in limits] == ["budget"]
    assert len(fake_ollama.tool_rounds) == 2
    said = limits[0]["detail"]
    assert "this turn" in said and "Continue picks up" in said and "Resume" not in said


def test_the_persons_own_setting_is_the_one_used(agent_client, fake_ollama):
    saved = agent_client.put("/preferences", json={"run_budget_tokens": 0})
    assert saved.status_code == 200
    fake_ollama.stats = {**fake_ollama.stats, "prompt_tokens": 900_000}
    fake_ollama.tool_script = _searches(3)
    assert not [event for event in _agent(agent_client) if event.get("type") == "limit"]


def test_a_working_turn_is_not_cut(agent_client, fake_ollama):
    """20,000 tokens, one skill step's worth, is spent by the fourth round of a working turn."""
    fake_ollama.tool_script = _searches(len(MEASURED_ROUNDS) - 1)
    costs, real = iter(MEASURED_ROUNDS), fake_ollama.chat_tools

    def costed(*args, **kwargs):
        fake_ollama.stats = {**fake_ollama.stats, "prompt_tokens": next(costs)}
        return real(*args, **kwargs)

    fake_ollama.chat_tools = costed
    events = _agent(agent_client)
    assert not [event for event in events if event.get("reason") == "budget"]
    assert len(fake_ollama.tool_rounds) >= 6


def test_stop_keeps_what_was_put_to_the_person_and_runs_nothing_more(agent_client, fake_ollama, monkeypatch):
    """Stop lands while the model writes its second reply: the change put to the person first stays theirs to allow, and
    nothing the second reply asked for runs. Every write in Chat waits for its card, so Stop has none to take back; one
    the person allowed keeps the Undo its row came with."""
    ran, real_run = [], agent.tools.execute_tool
    monkeypatch.setattr(agent.tools, "execute_tool", lambda s, name, args, **k: ran.append(name) or real_run(s, name, args, **k))
    fake_ollama.tool_script = [
        [{"name": "create_note", "arguments": {"content": "# Kept\n\nPut before Stop."}}],
        [{"name": "search_notes", "arguments": {"query": "running"}}, {"name": "create_note", "arguments": {"content": "# Late"}}],
    ]
    real = fake_ollama.chat_tools

    def stopped_in_the_second(*args, **kwargs):
        reply = real(*args, **kwargs)
        if len(fake_ollama.tool_rounds) == 2 and stops:
            for stop, _finished in list(stream_steps._running.values()):
                stop.set()
        return reply

    fake_ollama.chat_tools = stopped_in_the_second
    script = list(fake_ollama.tool_script)
    for stops, asked, calls in ((True, ["# Kept"], []), (False, ["# Kept", "# Late"], ["search_notes"])):
        ran.clear()
        fake_ollama.tool_rounds.clear()
        fake_ollama.tool_script = list(script)
        cards = [event for event in _agent(agent_client) if event.get("type") == "confirm"]
        assert [card["arguments"]["content"].split("\n")[0] for card in cards] == asked
        assert ran == calls
    assert not any("Kept" in note["content"] for note in agent_client.get("/entries").json())
