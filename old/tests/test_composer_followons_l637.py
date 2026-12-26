"""The follow-on rests of lane A5's L-chat-621 to 623 (LEDGER L-chat-637), on
the shared 1212 notebook, model on and model off alike (CHAT_PLAN decision 75):
"why" after a list answered the list again; "and the flights?" restated both
Japan facts; "what else" after cloud computing stopped at three notes with
Serverless unsaid; "compare my two runs" took the Serverless note as a run.
Fixed clock."""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture(params=["none", "model"])
def chain(request, session, monkeypatch):
    """Runs a conversation and returns the last answer. Model on, the model writes that answer
    (decision 75: it leads), so `chain.handed` is what the app gave it to answer from ("" when the
    app answered the turn itself)."""
    fake = request.getfixturevalue("fake_ollama") if request.param == "model" else None
    client = request.getfixturevalue("ai_client" if fake else "client")
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)

    def run(*questions: str) -> str:
        history: list[dict] = []
        for q in questions:
            seen = (len(fake.tool_rounds), len(fake.chat_calls)) if fake else (0, 0)
            ev = _chat(client, q, history)
            frame = (ev.get("frame") or [{}])[0].get("frame")
            history.append({"question": q, "answer": ev["text"], **({"frame": frame} if frame else {})})
        if fake:
            calls = fake.tool_rounds[seen[0]:] + fake.chat_calls[seen[1]:]
            run.handed = "\n".join(str(m.get("content")) for msgs in calls for m in msgs)
        return history[-1]["answer"]

    run.handed = ""
    return run


def _app_facts(handed: str) -> str:
    return "".join(handed.split("<<<data app facts>>>")[1:2]).split("<<<end data>>>")[0]


_GOALS = ["what are my goals", "list my goals", "show me my goals"]
_WHY = ["why", "why?", "and why?", "how come", "why those", "why that one", "where did that come from", "why is that"]


@pytest.mark.parametrize("first", _GOALS)
@pytest.mark.parametrize("why", _WHY)
def test_why_after_a_list_says_why_it_was_listed(chain, first, why):
    #: Read aloud: "I listed **Goals for this year** because it is your note on goals. It does not say why you chose them."
    said = chain(first, why)
    if chain.handed:
        assert "Goals for this year" in chain.handed and f"My request: {why}" in chain.handed, chain.handed[-600:]
        return
    assert "Goals for this year" in said, said
    assert "does not say why" in said, said
    assert "Deadlift 120kg" not in said and "Your five newest" not in said, said


_JAPAN = ["what do I know about Japan", "when am I going to Japan", "tell me about my Japan trip"]
_FLIGHTS = ["and the flights?", "what about the flights", "the flights?", "when are the flights", "and my flights?",
            "what about my flights?", "flights?", "and the flights"]


@pytest.mark.parametrize("first", _JAPAN)
@pytest.mark.parametrize("flights", _FLIGHTS)
def test_and_the_flights_says_the_flights_only(chain, first, flights):
    #: Read aloud: "Your flights are booked for 10 March, from your Japan trip note."
    said = chain(first, flights)
    if chain.handed:
        assert "Flights booked for 10 March" in chain.handed, chain.handed[-600:]
        return
    assert "10 March" in said, said
    assert "Tokyo 4 nights" not in said and "japan trip" not in said, said


_CLOUD = ["what do I know about cloud computing", "tell me about cloud computing"]
_ELSE = ["what else", "what else?", "anything else", "anything else?", "and what else", "what else do I have",
         "tell me more", "is there more"]


@pytest.mark.parametrize("first", _CLOUD)
@pytest.mark.parametrize("more", _ELSE)
def test_what_else_says_the_notes_not_yet_said(chain, first, more):
    said = chain(first, more)
    if chain.handed:
        said = chain.handed
    assert "Serverless" in said and "IaaS" in said, said[-600:]
    assert "That's all" not in said, said


_COMPARE = ["compare my two runs", "compare my runs", "compare my last two runs", "how do my two runs compare",
            "compare the two runs", "my two runs side by side", "compare my 5km runs", "compare both runs"]


@pytest.mark.parametrize("compare", _COMPARE)
def test_compare_my_runs_reads_the_runs(chain, compare):
    said = chain(compare)
    if chain.handed:
        assert "Serverless" not in _app_facts(chain.handed), chain.handed[-600:]
        said = chain.handed
    else:
        assert "Serverless" not in said and "functions" not in said, said
    assert "29:10" in said and "27:40" in said, said


@pytest.mark.parametrize("compare", ["compare them", "compare both of them", "compare those"])
def test_compare_after_the_runs_reads_the_runs(chain, compare):
    said = chain("how did my runs go", compare)
    if chain.handed:
        assert "Serverless" not in _app_facts(chain.handed), chain.handed[-600:]
        said = chain.handed
    else:
        assert "Serverless" not in said, said
    assert "29:10" in said and "27:40" in said, said
