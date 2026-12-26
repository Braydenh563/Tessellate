"""Runs the endpoint: a typo-corrected search counts its page total for the query that gave the hits (L-general-884)."""

from __future__ import annotations


def test_total_counts_the_corrected_query(client) -> None:
    for i in range(5):
        client.post("/entries", json={"content": f"dentist number {i}", "defer_filing": True})
    first = client.get("/search", params={"q": "dentst", "kind": "note", "limit": 2}).json()
    assert first["corrected"] == "dentist", first["corrected"]
    assert first["more"] is True
    assert first["total"] == 5, first["total"]
