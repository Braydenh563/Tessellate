"""L-chat-1904: a 7B did not reach for calculate, make_plan or ask_user. A request that names one of them is offered it
and, on a small model's first round, made to call it. Fake transport: what a real 7B then does is not checked here."""

from __future__ import annotations

import pytest

from tessellate.ai import agent_turn, tools, toolwords
from tessellate.core import deps
from tests.test_agent_small_model import _Models, _names, _no_act_reader, _Recorder, _Session  # noqa: F401

MOVES = [
    ("First tag the dentist note health, then pin the plumber note, then remind me on Friday to call the plumber", "make_plan"),
    ("Do three things: pin the Snowdon note, tag the plumber note urgent, and make a note called Shopping", "make_plan"),
    ("What is 15% of 240?", "calculate"),
    ("How much is 18 times 42?", "calculate"),
    ("I want to file my note under Work. Ask me which category, the only choice is Work.", "ask_user"),
    ("Ask me whether to continue. The only option is Yes.", "ask_user"),
    ("Open https://bread.example/ and tell me what it says", "browser_open"),
    ("Can you go to www.bread.example?", "browser_open"),
    ("On the page you have open, find where it mentions hydration", "browser_find"),
    ("Look for the opening hours on the web page I have open", "browser_find"),
    ("Where does it say hydration on the open page?", "browser_find"),
]
OTHERS = [
    "Remind me on Friday to call mum",
    "How many notes do I have?",
    "How much did the plumber cost?",
    "What did I first write about, and then what?",
    "Did anyone ask me about the boat?",
    "Open my note about https://bread.example/",
    "Save https://bread.example/ as a note",
    "Find my note on the landing page",
    "Read the rest of the page that is open in the browser",
]


@pytest.mark.parametrize("question,tool", MOVES)
def test_the_request_names_its_tool(app_state, question, tool):
    assert toolwords.named_move(question) == tool


@pytest.mark.parametrize("question", OTHERS)
def test_an_ordinary_request_names_none(app_state, question):
    assert toolwords.named_move(question) is None


#: Plan mode names the tool and lists no jobs, so the model still writes that plan. The two listed sentences above are
#: their own plan now and ask no model (`listed_jobs`, tests/test_listed_jobs_plan_1904.py).
ASKED = [("Tidy my notes. Plan this before you do any of it. Call make_plan with the goal and the steps, then carry the plan out.", "make_plan"), *MOVES[2:]]


@pytest.mark.parametrize("question,tool", ASKED)
def test_a_7b_is_offered_only_that_tool_and_made_to_call_it(monkeypatch, app_state, question, tool):
    from tessellate.ai import agent

    deps.get_config().set_preference("web_search_enabled", True)  # the browser tools are offered with it only
    seen = []
    real = agent._round_tools

    def watch(q, plan, state, loop, session):
        required, offered = real(q, plan, state, loop, session)
        seen.append((required, _names(offered)))
        return required, offered

    monkeypatch.setattr(agent, "_round_tools", watch)
    monkeypatch.setattr(agent.tools, "execute_tool", lambda *a, **k: {"ok": True})
    list(agent.run_agent(_Session(), question, [], _Models("qwen2.5:7b"), _Recorder(content="done")))
    assert seen[0] == (True, [tool])


@pytest.mark.parametrize("question,tool", MOVES)
def test_a_small_window_keeps_the_named_tool(app_state, question, tool):
    deps.get_config().set_preference("web_search_enabled", True)
    offered = tools.ollama_tools(list(dict.fromkeys([*tools.CORE_TOOLS, tool])))
    kept, _ = tools.within_budget(offered, 1500, tools.keep_first_for(question), agent_turn._plan_exempt(question))
    assert tool in _names(kept)
