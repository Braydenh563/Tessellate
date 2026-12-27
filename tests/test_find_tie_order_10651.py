"""Equal hits list newest first, not by kind name (L-search-10651)."""

from __future__ import annotations


def test_a_newer_note_leads_an_older_bookmark_of_the_same_score(client) -> None:
    client.post("/bookmarks", json={"url": "https://example.com/a", "title": "Wombat sightings"})
    client.post("/entries", json={"content": "Wombat sightings", "defer_filing": True})
    hits = client.get("/search", params={"q": "wombat sightings"}).json()["hits"]
    assert [hit["kind"] for hit in hits] == ["note", "bookmark"]
