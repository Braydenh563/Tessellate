"""Source text: the Library's Documents list has the same Rows/Cards switch as Boards & maps (the owner, 2026-12-13).

The browser code has no runner here, so the markup, the script and the CSS are read as text; the measured numbers
(card width equal to the boards gallery's, Enter opens, the choice survives a reload) came from a Playwright run."""

from __future__ import annotations

import re

from pathlib import Path

from tests._app_js import frontend_text, index_html_text

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css"


def _switch(html: str, ident: str) -> str:
    at = html.index(f'id="{ident}"')
    return html[html.rindex("<div", 0, at) :][:760]


def _docs_view_markup() -> str:
    return _switch(index_html_text(), "library-docs-view")


def test_the_documents_dock_has_the_boards_switch_markup() -> None:
    block = _docs_view_markup()
    boards = _switch(index_html_text(), "library-boards-view")
    for part in (
        'class="seg seg-compact library-view"',
        'data-library-view="list"',
        'data-library-view="grid"',
        '<i class="ph ph-rows"',
        '<i class="ph ph-squares-four"',
        'title="Rows"',
        'title="Cards"',
    ):
        assert part in block and part in boards, part


def test_the_switch_sits_beside_the_sort_in_the_documents_dock() -> None:
    html = index_html_text()
    sort = html.index('id="library-docs-sort"')
    assert 0 < html.index('id="library-docs-view"') - sort < 900


def test_one_list_of_switches_and_one_stored_choice() -> None:
    types, cards = frontend_text("library-doc-types.js"), frontend_text("library-cards.js")
    #: One selector, not a shared const: the global-scope ratchet (5834 names) has no room for one.
    # The pressed state and the click handler both read it, so a fourth switch cannot be missed by one.
    assert 'document.querySelectorAll("button[data-library-view]")' in types
    assert 'document.querySelectorAll("button[data-library-view]")' in cards
    assert index_html_text().count("data-library-view=") == 6
    assert 'prefs.get("libraryView"' not in frontend_text("boards-gallery.js")
    assert 'libraryView() === "list"' in frontend_text("boards-gallery.js")


def test_the_documents_list_follows_the_choice_with_one_class() -> None:
    types = frontend_text("library-doc-types.js")
    assert 'getElementById("library-docs-list")?.classList.toggle("library-docs-cards", libraryView() === "grid")' in types
    # Drawn before the rows arrive, so the list never flashes the other mode.
    docs = frontend_text("library-docs-images.js")
    assert re.search(r'showSkeletons\(list, 4, "li"\);\s+renderLibraryView\(\);', docs)


def test_a_card_is_the_row_element_so_every_action_is_the_same_code() -> None:
    docs = frontend_text("library-docs-images.js")
    # No second builder for a card: the tick, the opener, the kebab and the tree toggle are the row's own.
    assert docs.count("libraryDocsScroll.item = function") == 1
    assert "library-docs-cards" not in docs
    for part in ("cardOpener(title, openDoc", "kebabMenu(withLibraryCopyActions(", 'mk("input", "doc-list-tick")'):
        assert part in docs


def test_the_cards_use_the_boards_grid_track_and_tokens_only() -> None:
    css = CSS.read_text(encoding="utf-8")
    block = css[css.index("#library-docs-list.library-docs-cards {") :]
    block = block[: block.index("}")]
    assert "repeat(auto-fill, minmax(17rem, 1fr))" in block
    boards = css[css.index("#library-boards-grid:not(.library-list) {") :][:200]
    assert "repeat(auto-fill, minmax(17rem, 1fr))" in boards
    assert "var(--space-6)" in block
    assert not re.search(r"\d+px", block)
    # The page's words are the preview: the same sentence is not printed again under it.
    assert re.search(r"library-docs-cards \.doc-list-preview \{\s*display: none;", css)
    assert "-webkit-line-clamp: 6" in css[css.index(".doc-list-page-lines {") :][:200]


def test_the_help_names_the_switch() -> None:
    html = index_html_text()
    help_text = html[html.index('id="library-docs-help"') :][:2500]
    assert "Rows" in help_text and "Cards" in help_text
