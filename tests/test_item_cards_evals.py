"""A real model's reply that quotes a cited note's table gets that note's card (L-chat-656). Skipped without a model.

The unit twin (`tests/test_note_items_ex.py`) fakes the model's words; this asks the real chat answer path
(`/chat/stream`, notes only) and then `composer_items.cited` for the cards of what the reply said. A failure shows
counts and booleans only, never the model's text. Same seam as `test_harness_evals.py`.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tests.test_harness_evals import EVALS_MODEL, EVALS_URL, _answer, needs_a_model

#: Four rows of prices; the question needs the bike's price and the helmet's, two cells of the table.
PRICES = """# Shop prices

Prices at the cycle shop:

| Item | Price |
| --- | ---: |
| Bicycle | 450 |
| Helmet | 35 |
| Lock | 22 |
| Pump | 15 |
"""
QUESTION = "From my shop prices note, what do the bicycle and the helmet cost?"
#: Cells of three characters or more are what `composer_items._quoted` counts; the model is asked for two of them.
CELLS = ["bicycle", "450", "helmet", "lock", "pump"]


@pytest.fixture()
def prices(app_state, fake_embeddings, monkeypatch):
    from fastapi.testclient import TestClient

    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.api.app import create_app
    from tessellate.core import deps
    from tessellate.entry import manager
    from tests._clock import pin_clock

    pin_clock(monkeypatch, datetime(2026, 12, 20, 10, 0))
    client = OpenAICompatClient(base_url=EVALS_URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {EVALS_URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", EVALS_URL)
    config.set_preference("chat_model", EVALS_MODEL)
    with deps.get_db().session() as session:
        note_id = manager.create_entry(session, PRICES, "Money", []).id
        manager.create_entry(session, "Dentist appointment needs booking, the practice on King Street", "Health", [])
    return TestClient(create_app()), note_id


@pytest.mark.evals
@needs_a_model
def test_a_reply_that_quotes_a_cited_notes_table_gets_the_notes_card(prices):
    from tessellate.ai import composer_items
    from tessellate.core import deps

    client, note_id = prices
    events = _turn_notes_only(client)
    reply = _answer(events)
    meta = next((e for e in events if e.get("type") == "meta"), {})
    grounded = [{"note_id": row.get("id")} for row in meta.get("raw_results") or [] if isinstance(row, dict)]
    cited_the_note = any(g["note_id"] == note_id for g in grounded)
    quoted = sum(1 for cell in CELLS if cell in reply.lower())
    with deps.get_db().session() as session:
        found = composer_items.cited(session, [g["note_id"] for g in grounded], QUESTION, reply)
    cards = [c for c in (found or {}).get("items", []) if c.get("note_id") == note_id and c.get("kind") == "table"]
    streamed = any(e.get("type") == "panel" and e.get("panel") == "items" for e in events)
    print(f"\nITEM CARDS EVAL {EVALS_MODEL.rsplit('/', 1)[-1]}: reply {len(reply.split())} words, {quoted} table cells quoted, "
          f"note cited {cited_the_note}, cards for it {len(cards)}, stream drew a card panel {streamed}", flush=True)
    assert reply.strip(), "the turn ended with no words"
    assert cited_the_note, f"the note was not among the {len(grounded)} cited notes"
    assert quoted >= 2, f"the reply quoted {quoted} of the table's cells, so the check below is not about a quoting reply"
    assert len(cards) == 1, f"composer_items.cited gave {len(cards)} table cards for the cited note, with {quoted} cells quoted"


def _turn_notes_only(client) -> list[dict]:
    """The notes path with the model composing the words: tools off, so the answer is the notes' own."""
    import json

    with client.stream("POST", "/chat/stream", json={"question": QUESTION, "history": [], "use_tools": False}) as response:
        assert response.status_code == 200
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def test_the_item_card_eval_asks_for_two_cells_of_a_four_row_table():
    from tessellate.ai import composer_items

    [table] = composer_items.extract(PRICES)
    assert len(table["rows"]) == 4 and {"bicycle", "helmet"} <= {c.lower() for row in table["rows"] for c in row}
