"""L-chat-719 (the owner, INBOX 1908 j): "the composer and stuff doesnt take into
account or correctly integrate match by meaning".

One test per clause, each on a fixture whose right note shares no word with the
question (`tests/_meaning_proxy.py` is a concept-cluster stand-in, not a model),
then the eval's two numbers over the whole notebook (`tests/_meaning_eval_l719.py`).
"""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer, composer_meaning, composer_read, composer_records_floor, composer_select, note_rank
from tessellate.core import deps
from tests import _meaning_eval_l719 as ev
from tests import _meaning_proxy as proxy

TODAY = date(2026, 12, 20)
QUESTION = "what is happening with my car"
SEMANTIC = {"id": 2, "content": "Vehicle servicing\nThe sedan needs new tyres before winter, booked with Dave for 14 January.",
            "tags": [], "created_at": "2026-12-01T10:00:00", "match_info": {"type": "semantic", "score": 0.82}}
TITLED = {"id": 1, "content": "Car wash coupons\nTen percent off at the Shell station on Fridays.",
          "tags": [], "created_at": "2026-12-01T10:00:00", "match_info": {"type": "keyword", "terms": ["car"]}}


def _first_cited(notes: list[dict], question: str = QUESTION, embed=None) -> int | None:
    rows = composer.compose(question, notes, today=TODAY, embed=embed)["grounding"]
    return rows[0]["note_id"] if rows else None


def test_a_title_match_does_not_outrank_a_stronger_meaning_match():
    """(a) the lead order follows the score the records show."""
    ordered = note_rank.lead([TITLED, SEMANTIC], QUESTION)
    assert [n["id"] for n in ordered] == [2, 1]


def test_a_title_match_within_the_floor_still_leads():
    """A title note whose own meaning score is within the floor of the best keeps its lead (decision: 0.85 of the best)."""
    hybrid = {**TITLED, "match_info": {"type": "hybrid", "score": 0.75, "terms": ["car"]}}
    assert [n["id"] for n in note_rank.lead([SEMANTIC, hybrid], QUESTION)] == [1, 2]
    assert [n["id"] for n in note_rank.lead([TITLED, SEMANTIC], QUESTION, info={})] == [2, 1]


def test_with_no_scores_the_title_lead_is_unchanged():
    plain = [{k: v for k, v in n.items() if k != "match_info"} for n in (SEMANTIC, TITLED)]
    assert [n["id"] for n in note_rank.lead(plain, QUESTION)] == [1, 2]


def test_a_meaning_only_match_leads_the_answer():
    """(c) the note no word of the question is in leads, with the embedder and by its score alone."""
    assert _first_cited([SEMANTIC, TITLED], embed=proxy_embed) == 2
    #: In the title's own order too: the sentence that means the question outscores the title's.
    assert _first_cited([TITLED, SEMANTIC], embed=proxy_embed) == 2


def proxy_embed(texts):  # noqa: ANN001, ANN201
    return [proxy.vector(t) for t in texts]


def test_sentence_picking_scores_by_meaning_against_the_question():
    """(b) inside one note the sentence that means the question outscores the one that shares a word."""
    note = {"id": 7, "content": "Gym log\nThe fitness band came with a spare strap.\nSquats at 100 kg for five reps, then the treadmill.",
            "tags": [], "created_at": "2026-12-01T10:00:00", "match_info": {"type": "hybrid", "score": 0.9, "terms": ["fitness"]}}
    view = composer_read.read_note(note, 0)

    def best(embed) -> str:  # noqa: ANN001
        token = composer_meaning.READER.set(composer_meaning.Reader("how is my fitness going", embed) if embed else None)
        try:
            return composer_select.select("fact", ["fitness"], [view], limit=1)[0].text
        finally:
            composer_meaning.READER.reset(token)

    assert best(None).startswith("The fitness band"), "the words alone lead with the shared word"
    assert best(proxy_embed).startswith("Squats"), "by meaning the squats lead"


def test_the_records_floor_keeps_a_meaning_match_near_the_best():
    """(d) the second pass leaves the column its meaning matches: the cut is the search's own floor."""
    rows = [{"id": 1, "content": "Car wash coupons"}, {"id": 2, "content": "Vehicle servicing the sedan"}, {"id": 3, "content": "Party playlist"}]
    info = {1: {"type": "keyword", "terms": ["car"]}, 2: {"type": "semantic", "score": 0.82}, 3: {"type": "semantic", "score": 0.4}}
    cut = composer_records_floor.below_floor("what about my car", rows, {1}, info)
    assert cut == {3}


@pytest.fixture()
def client(app_state, fake_ollama):
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app

    deps.override_ai(embeddings=proxy.ProxyEmbeddingService(available=True))
    return TestClient(create_app())


def test_the_eval_numbers_over_the_whole_notebook(client):
    """Measured on the proxy embedder, never a real model (14 asks, `_meaning_eval_l719`).
    Before the change: 5 first cited the top meaning match, 5 had no records, 8 left the top match out of the column.
    The one ask left is "list everything about my workout": a list intent skips the notes search, so no meaning match is found to keep (LEDGER)."""
    rows = ev.run(client)
    summary = ev.summary(rows)
    assert summary["first_is_top"] == 13, summary
    assert summary["no_records"] == 1, summary
    assert summary["top_dropped"] == 1, summary
    assert [r["question"] for r in rows if not r["records"]] == ["list everything about my workout"]
