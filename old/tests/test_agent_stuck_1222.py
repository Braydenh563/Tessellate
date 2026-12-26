"""A model that makes the same call every round is stopped, and answers from what it read (audit 2026-12-22 b1
harness, fake transport): it ran seven rounds and ended "I stopped after 7 rounds of tool calls"."""

from __future__ import annotations

import pytest

from tessellate.ai import agent
from tests.test_harness_plan_card import _Models

LIST = {"name": "list_notes", "arguments": {}}


class _Stuck:
    """Answers only when it is offered no tools, or when `calls` runs out."""

    def __init__(self, calls=None):
        self.rounds, self.calls = 0, calls

    def chat_tools_stream(self, model, messages, offered, mode=None):
        self.rounds += 1
        call = LIST if self.calls is None else (self.calls.pop(0) if self.calls else None)
        if offered and call:
            yield {"final": {"content": "", "tool_calls": [call], "raw_tool_calls": []}}
            return
        yield {"content_delta": "You have one note, Boiler."}
        yield {"final": {"content": "You have one note, Boiler.", "tool_calls": [], "streamed": True}}


def _run(session, asked, model):
    return list(agent.run_agent(session, asked, [], _Models(), model))


def test_a_repeated_read_stops_at_the_second_and_answers(session, app_state):
    model = _Stuck()
    events = _run(session, "What are my notes about?", model)
    text = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    assert text.startswith("You have one note, Boiler.") and "I stopped after" not in text
    assert model.rounds == 3, "one read, one repeat, one answer"
    assert not [e for e in events if e["type"] == "limit"], "there is nothing to continue"


def test_an_act_gets_one_more_round_after_a_repeat(session, app_state):
    model = _Stuck([LIST, LIST, {"name": "create_category", "arguments": {"name": "Home"}}])
    events = _run(session, "Look at my notes and make a category called Home", model)
    assert [e for e in events if e.get("type") == "confirm" or e.get("call") == "create_category"], events


@pytest.mark.parametrize("asked", ["What are my notes about?", "Make a category called Home"])
def test_a_model_that_calls_with_no_tools_offered_still_ends(session, app_state, asked):
    class _Deaf(_Stuck):
        def chat_tools_stream(self, model, messages, offered, mode=None):
            self.rounds += 1
            yield {"final": {"content": "", "tool_calls": [LIST], "raw_tool_calls": []}}

    model = _Deaf()
    _run(session, asked, model)
    assert model.rounds <= 6, model.rounds
