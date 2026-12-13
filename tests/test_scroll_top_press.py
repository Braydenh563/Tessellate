"""Source text: a focus() that cancels a smooth scroll needs a real browser, which scratchpad/ui-sweeps/backtotop.js drives; this keeps the one call from coming back.

A plain focus() on the `.tab-page` that is itself the scroller (dashboard,
timeline, reminders) cancels the smooth scroll the click just started, so the
button did nothing there while Notes and Library (nested scrollers) worked.
Measured on the dashboard at 1440: scrollTop 580 before and after the press.
"""
from tests._app_js import app_js_text


def test_scroll_top_press_focuses_the_page_without_scrolling():
    js = app_js_text()
    start = js.index('button.addEventListener("click", () => {', js.index('button.id = "scroll-top"'))
    block = js[start : js.index("button.addEventListener(\"mousedown\"", start)]
    assert "scrollTo({ top: 0" in block
    assert ".focus({ preventScroll: true })" in block
    assert ".focus()" not in block


def test_the_document_editor_has_its_own_back_to_top_scroller():
    js = app_js_text()
    start = js.index("  documents: () => {")
    block = js[start : js.index("  library: () => {", start)]
    assert "#doc-editor .cm-scroller" in block and "#doc-preview" in block and "#doc-content" in block
    press = js[js.index('button.addEventListener("click", () => {', js.index('button.id = "scroll-top"')) :]
    press = press[: press.index("document.body.appendChild(button);")]
    assert 'target?.closest("#tab-documents")' in press
    assert 'tab === "documents" ? target?.clientHeight' in js
