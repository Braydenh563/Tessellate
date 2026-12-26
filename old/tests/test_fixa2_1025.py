"""dog1-1025 leftovers (fixa2). Browser checks: scratchpad/ui-sweeps/capturesave.js."""

from __future__ import annotations

from pathlib import Path
from tests._js_scope import unwrapped
from tests._css_paths import sheets
from tests._app_js import documents_text

ROOT = Path(__file__).resolve().parents[1]
LAZY_CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def test_capture_box_scrolls_inside_so_save_stays_in_view():
    # The stretch rule frees a scroller from its max-height; the capture box is
    # a stretched item too, and 30 lines pushed Save to y=981 at 800 high.
    # Since the footer class fix (45192e3) one rule caps every box in a
    # `.note-composer`, the capture box's shell among them.
    assert ".note-composer .note-surface-stretch .cm-editor .cm-scroller" in LAZY_CSS
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    capture = html[html.index('id="capture"') :]
    assert 'class="note-composer"' in capture[: capture.index("</section>")]
    #: In the first sheet since 2026-12-26: with the lazy one the row moved after the page was up.
    first = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "#capture .capture-commit-row {\n  position: sticky;" in first


DOCS_JS = documents_text()


def _body(head: str) -> str:
    start = DOCS_JS.index(head)
    return DOCS_JS[start : DOCS_JS.index("\n}\n", start)]


def test_blank_new_document_makes_no_row_until_the_first_edit():
    body = _body("async function createDocument(")
    # The blank path returns before the POST; only a template posts.
    assert body.index("startBlankDocument(") < body.index('apiJson("/documents"')
    blank = _body("async function startBlankDocument(")
    assert "/documents" not in blank, "a blank draft must not POST"
    assert "showNoDocument()" in blank


def test_document_sidebar_is_newest_edit_first():
    body = _body("function renderDocList(")
    assert "updated_at" in body and "sort(" in body


def test_settings_search_phone_ranks_other_devices_first():
    # Browser: scratchpad/ui-sweeps/settingsphone.js (findSettings("phone")[0]).
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    #: The group's head is a fold summary since 2026-12-13, its h3 classed `inline-h3`.
    assert '<h3 class="inline-h3" data-synonyms="phone phones tablet lan wifi">Other devices</h3>' in index
    find = unwrapped((ROOT / "frontend" / "js" / "settings-find.js").read_text(encoding="utf-8"))
    assert "row.synonyms.includes(w)" in find



def test_card_chrome_is_not_selectable_but_previews_are():
    # Browser: scratchpad/ui-sweeps/cardselect.js.
    css = sheets("00-tokens-shell.css", "01-forms-settings.css", "07-whiteboard-misc.css")
    assert ".library-card,\n#entry-list li {\n  -webkit-user-select: none;\n  user-select: none;" in css
    assert ".library-card-preview,\n#entry-list li .entry-content" in css
