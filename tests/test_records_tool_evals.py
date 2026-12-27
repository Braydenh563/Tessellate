"""L-chat-634 against a real model: asked something more of its newest notes than to be listed, the
model calls `read_records` and the page draws the same cards as the no-model answer, in the same order.

Same seam as `test_harness_evals.py` (TESSELLATE_EVALS_URL and TESSELLATE_EVALS_MODEL; skipped without them).
How often the model reached for the tool is printed with `-s`; what is asserted is that any layout drawn holds
the app's rows (CHAT_PLAN decision 75) and that the model used the tool at least once in RUNS.
"""

from __future__ import annotations

import pytest

from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_harness_evals import EVALS_MODEL, EVALS_URL, _calls, _turn, needs_a_model

pytestmark = [pytest.mark.evals, needs_a_model]

#: A plain list, in any order of words, is the app's own answer (`note_recency`, tests/test_newest_notes_asked_1227.py), so no
#: model is asked for one; a list with a second job is the model's (`more_than_a_list`).
ASKS = ["Look at my last dozen notes and tell me what they share.", "Take the last 12 notes I wrote, then pick the one I should finish first."]
RUNS = 2


@pytest.fixture
def records_notebook(app_state, fake_embeddings, monkeypatch):
    from fastapi.testclient import TestClient

    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.api.app import create_app
    from tessellate.core import deps

    client = OpenAICompatClient(base_url=EVALS_URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {EVALS_URL} and nothing is answering there")
    pin_clock(monkeypatch, base.NOW)
    with deps.get_db().session() as session:
        base.seed(session)
        base.seed_reminders(session)
        session.commit()
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", EVALS_URL)
    config.set_preference("chat_model", EVALS_MODEL)
    return TestClient(create_app())


def _card_ids(events: list[dict]) -> list[list[int]]:
    return [[i["id"] for i in e["layout"].get("items") or []] for e in events if e.get("type") == "panel" and e.get("panel") == "layout" and e["layout"].get("kind") == "cards"]


def test_the_model_reaches_for_the_records_and_draws_the_app_rows(records_notebook):
    from tessellate.api.chat_extra import record_events
    from tessellate.core import deps

    with deps.get_db().session() as session:
        app_rows = [r["_note"] for r in record_events(session, "the last 12 notes I wrote", now=base.NOW)[0]["result"]["rows"]]
        for ask in ASKS:
            assert not record_events(session, ask, now=base.NOW, model_up=True), f"a rule reads {ask!r}: no model is asked"
    used = 0
    for ask in ASKS:
        for _ in range(RUNS):
            events = _turn(records_notebook, ask)
            used += any(c.get("tool") == "read_records" for c in _calls(events))
            for ids in _card_ids(events):
                assert ids == app_rows[: len(ids)], (ask, ids, app_rows)
    print(f"\n  read_records called in {used} of {len(ASKS) * RUNS} turns", flush=True)
    assert used >= 1
