"""L-ui-modernisation-3248: a search with no match reads the same on every list: "0 of N", a glass and a hint."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_documents_counts_against_the_whole_list() -> None:
    text = frontend_text("library-docs-images.js")
    assert 'nounCount.dock("library-docs", found, "document", undefined, Math.max(found, libraryDocsScroll.whole || libraryDocsAll.length));' in text
    assert "if (!needle) libraryDocsScroll.whole = found;" in text


def test_all_says_how_to_go_on() -> None:
    text = frontend_text("library-render.js")
    assert 'setLabel(empty.querySelector(".empty-icon"), query ? "ph:magnifying-glass" : bin ? "ph:trash" : "ph:books");' in text
    assert 'query ? "Try fewer words, or clear the search."' in text
