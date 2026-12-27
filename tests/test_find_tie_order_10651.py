"""Equal hits list newest first, not by kind name (L-search-10651)."""

from __future__ import annotations


def test_a_newer_note_leads_an_older_bookmark_of_the_same_score(client) -> None:
    client.post("/bookmarks", json={"url": "https://example.com/a", "title": "Wombat sightings"})
    client.post("/entries", json={"content": "Wombat sightings", "defer_filing": True})
    hits = client.get("/search", params={"q": "wombat sightings"}).json()["hits"]
    assert [hit["kind"] for hit in hits] == ["note", "bookmark"]


def test_a_day_still_to_come_does_not_count_as_newest(client) -> None:
    client.post("/entries", json={"content": "Gannet watch", "defer_filing": True})
    client.post("/reminders", json={"text": "Gannet watch", "due_at": "2099-01-01T09:00:00"})
    hits = client.get("/search", params={"q": "gannet watch"}).json()["hits"]
    assert [hit["kind"] for hit in hits] == ["note", "reminder"]
