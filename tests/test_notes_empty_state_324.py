"""Notes empty state and meaning-search fallback (L-ui-modernisation-324)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_empty_notebook_is_not_a_meaning_search_with_no_rows() -> None:
    js = frontend_text("notes-list-view.js")
    assert "const notebookEmpty = allEntries.length === 0 && !noteSemanticLoaded();" in js
    assert "`${scope}: ${visible.length} of ${outOf}`" in js


def test_a_failed_meaning_search_falls_back_to_words_once() -> None:
    lazy = frontend_text("notes-lazy.js")
    assert "noteEngine.semanticDown = true;" in lazy and "return _loadEntries();" in lazy
    load = frontend_text("notes-list-load.js")
    assert "&& !semanticDown;" in load
    assert "semanticDown: false, fullTotal: 0" in frontend_text("notes-list.js")
