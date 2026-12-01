"""A note's own text must not become a live `javascript:` link.

`renderInlineMarkdown` turns `[text](url)` into an anchor. Without a scheme
allow-list, a note pasted from anywhere could carry a click-to-run script;
the CSP blocks it today, and this pins the second lock so a loosened CSP
never quietly reopens it. Static, because the suite cannot run the DOM.
"""
from pathlib import Path
from tests._app_js import app_js_text
from tests._app_js import frontend_text

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
def test_markdown_links_go_through_the_scheme_allow_list():
    src = app_js_text()
    assert "function safeHref(" in src
    # The `**bold**`/`code`/link/image grammar itself lives in appendInlineRun,
    # run once per gap between inline maths spans; renderInlineMarkdown only
    # cuts the maths out first and calls it (INBOX 423c).
    body = src[src.index("function appendInlineRun(") :]
    body = body[: body.index("\nfunction ", 1)]
    assert "a.href = safeHref(linkTarget)" in body, "the markdown link anchor must use safeHref"
    assert "a.href = linkUrl" not in body


def test_the_allow_list_is_what_it_says():
    src = app_js_text()
    fn = src[src.index("function safeHref(") :]
    fn = fn[: fn.index("\n}\n") + 3]
    assert "https?:" in fn and "mailto:" in fn
    assert 'return "#"' in fn


def test_a_bookmark_row_goes_through_the_same_allow_list():
    """INBOX 310, finding 3: a bookmark is saved with only a write-time
    scheme check, so the render side needs its own guard too, in case a
    bookmark saved before that check existed is still sitting in the
    database. `library.js` sets `link.href` straight from the saved URL;
    it must run it through the same `safeHref()` the markdown renderer
    uses, not a second, possibly-different check."""
    src = frontend_text("library.js")
    assert "link.href = safeHref(bookmark.url)" in src
    assert "link.href = bookmark.url" not in src
