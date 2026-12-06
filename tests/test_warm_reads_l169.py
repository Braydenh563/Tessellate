"""L-general-169: the insight and read routes' cold costs are paid at launch, not by the first request.

Warm, `/insights/patterns`, `/insights/day` and `/read` answer in 10 to 40 ms at
200 notes; the first call of each took 0.8 s, 1.6 s and up to 1.5 s (inflect's
engine, the recogniser's patterns, 3 ms of fact reading per note). The warm-up
fills those caches, so the pinned facts are what it leaves behind."""

from __future__ import annotations

from tessellate.ai import factgraph, insights, realise, warm_reads
from tessellate.core import deps


def _seed(client, count: int) -> None:
    for i in range(count):
        body = f"Note {i}: played golf on Saturday. I want to learn guitar. Went to the dentist on {1 + i % 28} March."
        assert client.post("/entries", json={"content": body, "category": "Health"}).status_code == 201


def test_warm_fills_the_fact_cache_for_the_notes_patterns_reads(client):
    _seed(client, 20)
    factgraph._CACHE.clear()
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    with deps.get_db().session() as session:
        wanted = len(insights.recent_notes(session))
    assert wanted == 20
    # The sample notes the warm-up reads add a few; every real note is cached.
    assert len(factgraph._CACHE) >= wanted


def test_patterns_builds_no_fact_after_the_warm_up(client, monkeypatch):
    _seed(client, 20)
    warm_reads._DONE["ran"] = False
    warm_reads.warm(deps.get_db().session)
    built: list[int] = []
    real = factgraph._note_facts
    monkeypatch.setattr(factgraph, "_note_facts", lambda note: built.append(note["id"]) or real(note))
    assert client.get("/insights/patterns").status_code == 200
    assert built == []


def test_warm_builds_the_plural_engine_once(client):
    realise._INFLECT.clear()
    warm_reads._DONE["ran"] = False
    warm_reads.warm()
    assert len(realise._INFLECT) == 1
    ran = warm_reads._DONE["ran"]
    warm_reads.warm()
    assert ran and len(realise._INFLECT) == 1
