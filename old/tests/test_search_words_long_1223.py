"""A passage pasted into a search box searches by its start (the Library's cold try, 2026-12-23): over 200 characters
the server refused, and the page said that nothing matches."""

from __future__ import annotations

import pytest

from tessellate.api import bounds

LONG = "zorblat " * 60


@pytest.mark.parametrize(
    "path", ["/library", "/contacts", "/documents", "/recordings", "/reminders", "/graph/match"]
)
def test_a_long_search_is_answered(client, path):
    assert len(LONG) > bounds.SEARCH_WORDS_MAX
    answer = client.get(path, params={"q": LONG})
    assert answer.status_code == 200, answer.text[:300]


def test_the_start_of_the_passage_is_what_is_looked_for(client):
    passage = " ".join(f"harbour{n}" for n in range(60))
    client.post("/entries", json={"content": passage})
    kinds = [item["kind"] for item in client.get("/library", params={"q": passage}).json()["items"]]
    assert "note" in kinds
