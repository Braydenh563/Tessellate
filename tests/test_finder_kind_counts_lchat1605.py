"""Source text: one test reads the finder script, the rest run the route. L-chat-1605: the finder's per-kind counts cover every hit the search reaches, not the first page's share. Model off."""

from __future__ import annotations

from tessellate.entry import manager


def test_a_kinds_count_is_not_capped_at_the_first_page(client, session):
    for n in range(35):
        manager.create_entry(session, f"# Kiln {n}\n\nThe kiln fires at night.")
    session.commit()
    body = client.get("/search", params={"q": "kiln", "limit": 30}).json()
    assert body["more"] is True and len(body["hits"]) == 30
    assert body["found"]["note"] == 35, body["found"]


def test_a_one_page_search_counts_its_hits(client, session):
    for n in range(3):
        manager.create_entry(session, f"# Kiln {n}\n\nThe kiln fires at night.")
    session.commit()
    body = client.get("/search", params={"q": "kiln", "limit": 30}).json()
    assert body["more"] is False and body["found"]["note"] == 3


def test_the_finder_chips_read_the_routes_counts_when_there_is_a_next_page():
    from pathlib import Path

    js = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "search.js").read_text(encoding="utf-8")
    assert "hits.length && !finderState.more ? {} : { ...(body.found || {}) }" in js
    assert "if (!finderState.more) for (const hit of hits)" in js
