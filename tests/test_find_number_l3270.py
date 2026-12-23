"""L-general-3270: Find anything finds a number typed with or without its thousands comma."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize(("note", "typed"), [("Quote from Ali $18,500 for the kitchen", "18500"), ("Quote from Ali 18500 for the kitchen", "18,500"), ("Loan of 1,250,000 agreed", "1250000")])
def test_a_number_is_found_however_its_thousands_are_written(client, note, typed):
    made = client.post("/entries", json={"content": note}).json()
    for q in (typed, f"quote {typed}" if "Quote" in note else typed):
        hits = client.get("/search", params={"q": q}).json()["hits"]
        assert [h["id"] for h in hits if h["kind"] == "note"][:1] == [made["id"]], (q, hits)
