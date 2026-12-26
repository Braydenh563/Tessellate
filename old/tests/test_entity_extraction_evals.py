"""Entity extraction on a real model (LEDGER L-graph-119): recall of the names a note carries, and junk names.

Needs a real model (`pytest -m evals`, TESSELLATE_EVALS_URL and _MODEL). The call is
`entities.suggest_entities_with_kinds`, the one completion `extract_entities_pass` makes per note on the
utility model; the pass itself only stores what that returns. Nine short notes, one call each.

Recall is the share of expected names (people, places, organisations, projects) that come back,
matched on case-folded whole names or a first name of one. Junk is a returned name that is only a
month, a weekday or a common word that happens to start a sentence: the model reading capital
letters as names. The bars are set for a small local model, low enough that only a regression in the
prompt or its parsing crosses them; the measured numbers are printed, so run with `-s`.
"""

from __future__ import annotations

import os

import pytest

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
pytestmark = pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")

MIN_RECALL = 0.6
MAX_JUNK = 3

#: (note, the names it carries, the words that are not names).
CASES = [
    ("Met Priya Raman at the Leeds office on Tuesday to plan the Harbour Lights project.",
     ["Priya", "Leeds", "Harbour Lights"], ["Tuesday"]),
    ("Today I called Dr Okafor about the scan results. Waiting until Friday for the letter.",
     ["Okafor"], ["Today", "Friday", "Waiting"]),
    ("Sam and Jo are driving to Edinburgh in March for the Fringe, and Sam booked the hotel.",
     ["Sam", "Jo", "Edinburgh"], ["March"]),
    ("Remember to send the invoice to Brightwell Ltd before the end of June.",
     ["Brightwell"], ["Remember", "June"]),
    ("Started the Kestrel migration with Tomasz. Monday we cut over the database, Thursday we review.",
     ["Kestrel", "Tomasz"], ["Monday", "Thursday", "Started"]),
    ("Dinner at Marta's flat in Lisbon was lovely. Everyone brought something from home in October.",
     ["Marta", "Lisbon"], ["Dinner", "Everyone", "October"]),
    ("Our book club at Foxglove Books reads Daniel Kehlmann next. Saturday meeting moved to 7pm.",
     ["Foxglove Books", "Daniel Kehlmann"], ["Saturday", "Our", "Next"]),
    ("Maybe I should learn to bake sourdough this winter. Nothing to buy yet, only flour.",
     [], ["Maybe", "Nothing", "Winter", "Sourdough"]),
    ("Anika from Northwind Bank rang about the mortgage. Call her back on Wednesday after 2pm.",
     ["Anika", "Northwind Bank"], ["Wednesday", "Call"]),
]


def _matches(name: str, expected: str) -> bool:
    got, want = name.casefold(), expected.casefold()
    return got == want or got in want.split() or want in got.split()


@pytest.mark.evals
def test_a_real_model_names_the_people_and_places_and_not_the_calendar(app_state):
    from tessellate.ai import entities
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.core import deps

    client = OpenAICompatClient(base_url=URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", URL)
    config.set_preference("chat_model", MODEL)
    expected_total = hit = junk = 0
    missed: list[str] = []
    for text, names, not_names in CASES:
        found = [name for name, _kind in entities.suggest_entities_with_kinds(text, deps.get_model_manager(), client)]
        for want in names:
            expected_total += 1
            if any(_matches(name, want) for name in found):
                hit += 1
            else:
                missed.append(want)
        junk += sum(1 for name in found if any(name.casefold() == word.casefold() for word in not_names))
    recall = hit / expected_total
    print(f"\n  entities: recall {hit} of {expected_total} ({100 * recall:.0f}%), junk names {junk}, missed {missed}")
    assert recall >= MIN_RECALL, f"recall {hit} of {expected_total} ({100 * recall:.0f}%), {100 * MIN_RECALL:.0f}% wanted; missed {missed}"
    assert junk <= MAX_JUNK, f"{junk} junk names (months, weekdays, sentence-initial words), at most {MAX_JUNK} allowed"
