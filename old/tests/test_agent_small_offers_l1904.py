"""L-chat-1904: a 7B is handed `calculate` for a sum and `make_plan` for a request spelt out in steps."""

from __future__ import annotations

import pytest

from tessellate.ai import agent_policy, agent_turn
from tessellate.ai.tools.tool_schema import asks_for_plan

SMALL = agent_policy.size_tier("Qwen2.5-7B-Instruct-Q4_K_M")


def _offered(question: str) -> list[str]:
    return agent_turn._focus_names(question, [], [], None, SMALL) or []


@pytest.mark.parametrize("question", ["What is 15% of 240?", "How much is 18 times 42?", "what's 12 x 9"])
def test_a_sum_is_offered_calculate(question):
    assert "calculate" in _offered(question)


@pytest.mark.parametrize("question", [
    "First tag the dentist note health, then pin the plumber note, then remind me on Friday to call the plumber",
    "Do three things: pin the Snowdon note, tag the plumber note urgent, and make a note called Shopping",
])
def test_a_request_in_steps_is_offered_make_plan(question):
    assert SMALL.narrow_toolbox and "make_plan" in _offered(question)


@pytest.mark.parametrize("question", [
    "Pin my dentist note", "What did I do first thing on Monday, and then later?",
    "what are the three things I know about Lisbon", "I ran 5 times this week, what did I write about it",
])
def test_an_ordinary_request_gets_no_plan(question):
    assert not asks_for_plan(question)
