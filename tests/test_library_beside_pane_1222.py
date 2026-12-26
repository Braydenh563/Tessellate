"""Source text: the Bookmarks and Contacts pages beside their lists are app JS and CSS, which pytest cannot run.

The owner, 2026-12-22: Bookmarks and Contacts "still feel a little barren". With three bookmarks 92% of the page was bare
at 2000 wide and 74% at 1000. Both are now the list beside the page of the chosen one, on `sidePane`, and a page of its own
in a narrow window; 92% is 72%, 74% is 44%."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text, frontend_text

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
PANE_CSS = (ROOT / "frontend" / "css" / "file-preview-lazy.css").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")


def test_three_pages_share_one_pane():
    """Files, Bookmarks and Contacts: which row is shown, keeping it and drawing it again is written once."""
    for name in ("file-preview.js", "library-bookmark-page.js", "contacts.js"):
        js = frontend_text(name)
        assert "sidePane({" in js, name
        assert "matchMedia(" not in js and 'createElement("aside")' not in js, name


def test_the_room_is_there_from_the_first_paint():
    """The column is the page's own markup and the list's stylesheet, so nothing moves when the pane arrives."""
    for ident in ("bookmark-list", "contacts-list", "recordings-list"):
        before = HTML[: HTML.index(f'id="{ident}"')]
        assert "beside-list" in before[-60:], ident
    assert HTML.count('class="card glass beside"') == 3
    assert "@media (min-width: 820px) {\n  .beside:not(.is-bare) {" in CSS


def test_a_bookmark_has_one_page_and_one_edit_form():
    """The pane and the sheet show the same page; the row's old details card and its form in the row are gone."""
    page = frontend_text("library-bookmark-page.js")
    assert "openSheet({" in page and "bookmark-edit-form" in page and "named-in" in page
    rows = frontend_text("library-contents.js")
    assert "bookmark-edit-form" not in rows and "toggleDetails" not in rows
    assert "detailsCard" not in frontend_text("library-links.js")
    assert 'LAZY_MODULES.bookmarkPage = ["/css/file-preview-lazy.css", "/js/side-pane.js", "/js/library-offers.js", "/js/picture-name.js", "/js/pick-row.js", "/js/library-bookmark-page.js"];' in app_js_text()


def test_unsaved_words_hold_the_pane():
    """Walking the list, or the list drawn again, never throws away an edit in the pane."""
    assert "hold" in frontend_text("side-pane.js") and "hold:" in frontend_text("library-bookmark-page.js")


def test_a_contact_has_one_page_for_the_pane_and_the_sheet():
    page = frontend_text("contact-page.js")
    assert page.count("function contactPageBody(") == 1
    assert "openSheet({" in frontend_text("contacts.js")


def test_a_suggestion_has_add_and_not_now_and_undo():
    js = frontend_text("library-offers.js")
    assert '"Not now"' in js and "/offers/not-now" in js and "offerUndo(" in js
    assert "innerHTML" not in js


def test_the_row_shown_is_a_tint():
    assert ".is-shown" in PANE_CSS and "var(--accent-soft)" in PANE_CSS


def test_an_empty_files_page_is_not_laid_out_as_a_list_and_its_page():
    """Its bar stopped at 970 of 1,424px and "No files yet" stood in the left half: the columns' `align-items: start`
    reached the empty state's flex column."""
    rule = CSS.split(".recordings-empty, .contacts-empty) {", 1)[1].split("}", 1)[0]
    assert "align-items: stretch;" in rule


def test_tab_passes_the_rows_and_the_arrows_choose():
    """Tab from the fifth bookmark reached the page after 110 controls, and it showed the last one by then. One set of
    keys for all three pages: a passing Tab leaves the page, ArrowRight goes into it, ArrowLeft back to its row."""
    pane = frontend_text("side-pane.js")
    assert 'tabbing = event.key === "Tab"' in pane and "!tabbing && itemAt(" in pane
    assert '"ArrowRight"' in pane and '"ArrowLeft"' in pane
    for name in ("file-preview.js", "library-bookmark-page.js", "contacts.js"):
        assert "refAt:" in frontend_text(name), name


def test_an_empty_pages_one_button_is_filled():
    """The bar hides its filled button on an empty page (DESIGN.md), so the empty state's is the main one."""
    for act in ("new-document", "upload", "add-link", "capture"):
        assert f'<button class="small" type="button" data-empty-action="{act}">' in HTML, act
    assert 'make.className = "small";' in frontend_text("contacts.js")


def test_neighbouring_pictures_share_their_lines():
    """Text ended at 370 on five cards and 393 on the sixth: the name, the facts and the description are rows of the gallery."""
    rule = CSS.split(".library-image-tile:has(> .library-image-frame) {", 1)[1].split("}", 1)[0]
    assert "grid-template-rows: subgrid;" in rule and "grid-row: span 4;" in rule


def test_leaving_move_to_folder_leaves_the_folder():
    """Cancel, Escape and the backdrop each saved an empty folder name: the bookmark left its folder with no word said."""
    dialog = frontend_text("dialogs.js").split("function promptDialog(", 1)[1]
    assert 'leave = ""' in dialog and "() => close(leave)" in dialog
    move = frontend_text("library-links.js").split("async function moveToFolder(", 1)[1].split("\n  }\n", 1)[0]
    assert "{ leave: was }" in move and move.index("value === was") < move.index("apiJson(")


def test_escape_unmakes_a_folder_just_made():
    links = frontend_text("library-links.js")
    assert "if (!keep && undo) return undo();" in links
    assert "filter((folder) => folder !== name)" in links.split("async function newFolder(", 1)[1]
