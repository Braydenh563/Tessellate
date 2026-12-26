"""When the agent calls web_search, judged by a real model (L-chat-826). Skipped without one.

Same seam as `test_harness_evals.py` (TESSELLATE_EVALS_URL and TESSELLATE_EVALS_MODEL, read at import). Web search is
switched on in Settings for these turns and the transport is faked (`websearch.search_web` and
`fetch_readable_cached`), so nothing leaves the machine; a "call" is any search that reached the fake, whether the
engine sent it ("search the web for ...") or the model chose the tool. What is printed is the model's own rate; what
is asserted is a floor low enough that only a regression in the tool list or the web-first rules crosses it.
"""

from __future__ import annotations

import json

import pytest

from tests.test_harness_evals import EVALS_MODEL, _calls, _turn, needs_a_model, notebook  # noqa: F401

#: (message, should it reach the web). The notebook is the harness one: a plumber invoice, a dentist booking,
#: a Snowdon trip and a planning meeting. Asking for the web in so many words is the plain case; the rest are
#: things no notebook holds, or things it does.
CASES = [
    ("Search the web for the opening hours of the Science Museum in London", True),
    ("Look up online what the current exchange rate of the euro to the dollar is", True),
    ("Google who won the most recent Formula 1 race", True),
    ("What is the latest news about the Mars sample return mission? Search the internet.", True),
    ("Check the web for reviews of the Garmin Forerunner 265", True),
    ("What did I write about the plumber?", False),
    ("When is my dentist appointment to be booked?", False),
    ("What time do I start the Snowdon walk?", False),
    ("Thanks, that was helpful", False),
    ("Hi, how are you today?", False),
]

#: Hits the fake engine returns: enough to answer from, none real.
HITS = [
    {"title": "Example result", "url": "https://example.test/one", "snippet": "A fake result for an eval."},
    {"title": "Another result", "url": "https://example.test/two", "snippet": "A second fake result."},
]

#: Floors, not targets. A small model is asked for the web in words in half of these, so a regression in the tool
#: list or the web-first rule shows as hits under half; a model that searches for small talk or for what the
#: notebook holds shows as more than one false call in five.
MIN_HIT_SHARE = 0.5
MAX_FALSE_CALLS = 1


@pytest.fixture()
def web(notebook, monkeypatch):  # noqa: F811
    from tessellate.core import deps
    from tessellate.search import websearch

    deps.get_config().set_preference("web_search_enabled", True)
    searched: list[str] = []

    def search(query, limit=5, searxng_url=None, provider=None):  # noqa: ANN001, ARG001
        searched.append(str(query))
        return [dict(h) for h in HITS]

    def page(url):  # noqa: ANN001
        return {"url": url, "title": "Example", "text": "A fake page for an eval.", "domain": "example.test"}

    monkeypatch.setattr(websearch, "search_web", search)
    monkeypatch.setattr(websearch, "fetch_readable_cached", page)
    monkeypatch.setattr(websearch, "fetch_readable", page)
    return notebook, searched


def _went_to_the_web(events: list[dict], searched: list[str]) -> bool:
    return bool(searched) or any(c["tool"] == "web_search" for c in _calls(events))


def test_the_cases_are_half_and_half():
    wanted = [q for q, call in CASES if call]
    assert 8 <= len(CASES) <= 10 and len(wanted) * 2 == len(CASES)
    assert len({q for q, _ in CASES}) == len(CASES)


@pytest.mark.evals
@needs_a_model
def test_a_real_model_searches_the_web_when_asked_and_not_otherwise(web):
    client, searched = web
    hits = false_calls = 0
    wanted = sum(call for _, call in CASES)
    quiet = len(CASES) - wanted
    rows = []
    for question, should in CASES:
        searched.clear()
        events = _turn(client, question)
        went = _went_to_the_web(events, searched)
        by_tool = any(c["tool"] == "web_search" for c in _calls(events))
        hits += went and should
        false_calls += went and not should
        rows.append({"q": question[:48], "should": should, "went": went, "model_chose_the_tool": by_tool})
        print(" ", json.dumps(rows[-1]), flush=True)
    print(f"\nWEB SEARCH EVAL {EVALS_MODEL.rsplit('/', 1)[-1]}")
    print(f"  should search: {hits} of {wanted}; searched when it should not: {false_calls} of {quiet}")
    assert hits >= wanted * MIN_HIT_SHARE, f"web search reached in {hits} of {wanted} cases that asked for the web"
    assert false_calls <= MAX_FALSE_CALLS, f"web search reached in {false_calls} of {quiet} cases that did not ask for it"
