"""Source text: the finder's count line and the route's total are read from text; the live region needs a browser (L-ui-modernisation-330)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_summary_says_n_of_total_and_nothing_matched() -> None:
    js = frontend_text("search.js")
    assert "`${rows.length} of ${finderState.total} results`" in js
    assert '["Nothing matched.", ...finderState.notices]' in js
    assert "if (body.total != null) finderState.total = body.total;" in js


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
