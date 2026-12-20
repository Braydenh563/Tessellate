"""Audit 1028 Documents UX rows U7, U8, U10, U11, U43 (find panel) and D7.

Browser checks: the docux agent's sweeps (code font, phone mode, find panel
sizes, a 100k-character prose pass); these pin the source that makes them so.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import documents_text, index_html_text

ROOT = Path(__file__).resolve().parents[1]
DOCS_JS = documents_text()
LAZY_CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
EDITOR_CSS = (ROOT / "frontend" / "css" / "09-editor.css").read_text(encoding="utf-8")
INDEX = index_html_text()


def _fn(name: str, source: str = DOCS_JS) -> str:
    start = source.index(f"function {name}(")
    return source[start : source.index("\n}\n", start)]


def _rule(css: str, selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, f"{selector} has no rule"
    return match.group(1)


def test_u7_code_documents_use_a_monospace_stack():
    body = _rule(LAZY_CSS, ".doc-editor .cm-editor.doc-content-code :is(.cm-content, .cm-gutters)")
    assert "font-family: var(--mono, ui-monospace" in body and "monospace)" in body


def test_u8_a_blank_document_opens_in_edit_without_changing_the_stored_view():
    assert "function setDocView(mode, { persist = true } = {})" in DOCS_JS
    assert "if (persist) try {\n    if (!docViewState.held) prefs.set(DOC_VIEW_KEY, docView);" in DOCS_JS
    blank = _fn("showNoDocument")
    assert 'if (docView === "rendered") setDocView("live", { persist: false });' in blank


def test_u10_image_opens_a_picker_and_uploads_to_the_media_store():
    assert 'if (action.custom === "image" || action.custom === "video") {\n    docImagePick(box, boxId, action.custom === "video");' in DOCS_JS
    pick = _fn("docImagePick")
    # The picker takes a video too since L-documents-68 (a player from this origin).
    assert 'type = "file"' in pick and '"image/*,video/mp4,video/webm,.mp4,.webm"' in pick
    upload = _fn("docImageUpload")
    assert '"/media/upload"' in upload and "authHeaders()" in upload
    # The old stub is the fallback when the upload fails.
    assert "docImageStub(box, boxId" in upload and "function docImageStub(" in DOCS_JS


def test_u11_there_is_one_insert_and_it_is_the_slash_menu():
    # U11 asked for two distinct Insert menus; DX6 (1102) made it one catalogue,
    # so the intent (no menu listing the same row twice) is now kept by having
    # no menu of its own at all.
    menus = DOCS_JS[DOCS_JS.index("const EDITOR_TOOLBAR_MENUS") : DOCS_JS.index("const EDITOR_TOOLBAR_BUTTONS")]
    assert 'label: "Links and media"' not in menus and 'label: "Block"' not in menus and 'label: "Heading"' not in menus
    assert 'id="doc-toolbar-insert" data-md="insert"' in INDEX
    assert 'insert: { custom: "insert" }' in DOCS_JS and "editorOpenMenuByShortcut();" in DOCS_JS


def test_find_panel_is_tokened_with_a_tappable_close_button():
    assert ".cm-search" not in EDITOR_CSS  # moved to the lazy sheet, boot bytes down
    #: The note's find bar shares these rules since L-world-class-17, hence the `:is()`.
    scope = ":is(.doc-editor, .note-surface)"
    for selector in (f"{scope} .cm-search .cm-textfield", f"{scope} .cm-search .cm-button"):
        assert "border-radius: var(--radius-md)" in _rule(LAZY_CSS, selector)
    close = _rule(LAZY_CSS, f'{scope} .cm-search button[name="close"]')
    #: One rule on the target token (44 on a phone, 10-responsive.css), which the two coarse copies also read; it replaced a 24px
    #: desktop floor plus two coarse copies (L-documents-140 measured 28x28 at 1440).
    assert "min-width: var(--target-min)" in close and "min-block-size: var(--target-min)" in close


def test_d7_large_documents_check_a_window_not_the_whole_text():
    assert re.search(r"const DOC_PROSE_WINDOW_CHARS = \d+;", DOCS_JS)
    window = _fn("docProseWindow")
    assert "text.length <= DOC_PROSE_WINDOW_CHARS" in window and "visibleRanges" in window
    render = _fn("renderDocProse")
    assert "docProseWindow(text)" in render and "text.slice(win.from, win.to)" in render
    assert "docProseScrolled" in DOCS_JS
