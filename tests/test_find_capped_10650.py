"""A search that fills the engine's candidate pool says its count is a floor ("200+"), never an exact total (L-search-10650)."""

from __future__ import annotations

from tessellate.search import engine


def test_a_full_candidate_pool_marks_the_total_as_capped(client, monkeypatch) -> None:
    monkeypatch.setattr(engine, "CANDIDATE_DEPTH", 4)
    for i in range(7):
        client.post("/entries", json={"content": f"quokka number {i}", "defer_filing": True})
    body = client.get("/search", params={"q": "quokka", "kind": "note", "limit": 2}).json()
    assert body["total"] == 4 and body["capped"] is True
    #: What is listed stays the best few; how many hold the word is every one, per kind too (L-general-10653).
    assert body["everywhere"] == body["found"]["note"] == 7


def test_a_search_inside_the_pool_is_exact(client) -> None:
    for i in range(3):
        client.post("/entries", json={"content": f"numbat number {i}", "defer_filing": True})
    body = client.get("/search", params={"q": "numbat", "kind": "note", "limit": 2}).json()
    assert body["total"] == 3 and body["capped"] is False and body["everywhere"] is None
