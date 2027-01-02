"""Source text: the finder's count line and the route's total are read from text; the live region needs a browser (L-ui-modernisation-330)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_summary_says_n_of_total_and_nothing_matched() -> None:
    js = frontend_text("search.js")
    #: The total is a floor ("200+") when the ranking filled its pool (L-search-10650) and nothing counted past it
    #: (L-general-10653: `everywhere` is every match, as the Library and the Timeline count them).
    assert "`${shown} of ${total.toLocaleString()}${finderState.capped && !finderState.everywhere ? \"+\" : \"\"} results`" in js
    assert '["Nothing matched.", ...finderState.notices]' in js
    assert "if (body.total != null) [finderState.total, finderState.capped] = [body.total, Boolean(body.capped)];" in js


def test_route_reports_total_on_the_first_page(tmp_path) -> None:
    """Route reports total on the first page: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    src = (__import__("pathlib").Path(__file__).parents[1] / "src/tessellate/api/routes_search.py").read_text()
    # The total moved into `_page_total` with the extra kinds (L-general-183); the wiring is the same.
    assert '"total": _page_total(page, more, len(hits), len(extras), lambda: _deep_total(' in src
    assert "return (deep() if more else shown) + extra" in src


def test_search_total_counts_past_the_page(client) -> None:
    for i in range(5):
        client.post("/entries", json={"content": f"zebrafinch number {i}", "defer_filing": True})
    first = client.get("/search", params={"q": "zebrafinch", "kind": "note", "limit": 2}).json()
    assert len(first["hits"]) == 2 and first["more"] is True
    assert first["total"] == 5
    second = client.get("/search", params={"q": "zebrafinch", "kind": "note", "limit": 2, "page": 2}).json()
    assert second["total"] is None
    last = client.get("/search", params={"q": "zebrafinch", "kind": "note", "limit": 10}).json()
    assert last["more"] is False and last["total"] == 5


def test_first_page_ranks_once_and_writes_up_only_its_own_hits(client, monkeypatch) -> None:
    """L-general-797: the count came from a second whole search, and every candidate got a snippet and an
    explanation; the page and its total now come from one ranking, and only the returned rows are written up."""
    from tessellate.search import engine

    for i in range(6):
        client.post("/entries", json={"content": f"kingfisher sighting {i}", "defer_filing": True})
    calls = {"ranked": 0, "hits": 0}
    ranked, hit_for = engine._ranked, engine._hit_for

    def counting_ranked(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls["ranked"] += 1
        return ranked(*args, **kwargs)

    def counting_hit(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls["hits"] += 1
        return hit_for(*args, **kwargs)

    monkeypatch.setattr(engine, "_ranked", counting_ranked)
    monkeypatch.setattr(engine, "_hit_for", counting_hit)
    found = client.get("/search", params={"q": "kingfisher", "kind": "note", "limit": 2}).json()
    assert found["more"] is True and found["total"] == 6
    assert calls == {"ranked": 1, "hits": 3}, calls  # the page plus the one row that says there is a next page


def test_a_filter_alone_still_counts_every_match(client) -> None:
    """A filter with no words reads as deep as it is asked to, so its total is counted at the deepest page's depth."""
    for i in range(5):
        client.post("/entries", json={"content": f"plover note {i}", "defer_filing": True})
    found = client.get("/search", params={"q": "kind:note", "limit": 2}).json()
    assert len(found["hits"]) == 2 and found["more"] is True
    assert found["total"] == 5
