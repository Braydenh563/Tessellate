"""L-timeline-6600: a document opening with a --- property block previewed as "---" on the Timeline."""

from __future__ import annotations


def _preview(client, title: str, content: str) -> str:
    client.post("/documents", json={"title": title, "content": content}).raise_for_status()
    rows = client.get("/timeline").json()["rows"]
    return next(row["preview"] for row in rows if row["kind"] == "document" and row["title"] == title)


def test_the_property_block_is_not_the_preview(client) -> None:
    block = "---\ntype: Meeting\ndate: 2026-12-20\n---\n"
    assert _preview(client, "Harbor sync", block + "# Harbor sync\n\n---\n\n- [ ] Book the venue\n") == "Book the venue"


def test_a_heading_that_only_repeats_the_title_is_passed_over(client) -> None:
    assert _preview(client, "Roadmap", "# Roadmap\n\nShip in March.\n") == "Ship in March."
    assert _preview(client, "Only", "# Only\n") == ""
    assert _preview(client, "Other", "# A different heading\nbody") == "A different heading"
