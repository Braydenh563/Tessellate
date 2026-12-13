"""D52 (audit 1028): the editor's open documents as a tab strip.

The behaviour is measured by `scratchpad/ui-sweeps/doctabs.js` (strip shows
with two documents of any kind, a click and an arrow key switch, a tab's own
x, the Delete key and a middle-click close, the list hides it). What a sweep
does not see is the wiring: the file must load after documents.js in the
Library bundle, documents.js must call it where a document opens and where
the page goes blank, and the markup must be a `.tabs-line` with words only.

The owner, 2026-12-13: "why is the close file and tabs only on the code and
diagrams?? also I feel like the tabs should have x buttons to close rather
than having to be on the file and press the close file button". The strip
took only what `docIsCodeFile()` called code (a diagram passed by accident:
not `previewable`), and the one Close file button closed the open tab only.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import index_html_text

from tests._app_js import documents_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
APP = (JS / "app.js").read_text(encoding="utf-8")
DOCS = documents_text()
TABS = (JS / "documents-tabs.js").read_text(encoding="utf-8")
HTML = index_html_text()


def test_the_tabs_file_loads_in_the_library_bundle_after_documents_js() -> None:
    assert APP.index('"/js/documents.js"') < APP.index('"/js/documents-tabs.js"')
    assert '/js/documents-tabs.js' not in HTML, "lazy: not a boot script"


def test_documents_js_calls_it_when_a_document_opens_and_when_the_page_goes_blank() -> None:
    opened = DOCS.index("async function openDocument(id) {")
    body = DOCS[opened : DOCS.index("\n}\n", opened)]
    shown = 'new CustomEvent("doc-shown", { detail: doc })'
    assert shown in body
    assert body.index("currentDoc = doc;") < body.index(shown) < body.index("docRestorePosition(doc.id);")
    blank = DOCS.index("function showNoDocument() {")
    assert 'new CustomEvent("doc-shown", { detail: null })' in DOCS[blank : DOCS.index("\n}\n", blank)]


def test_a_tab_keeps_its_place_and_every_document_enters() -> None:
    """Every kind the editor opens joins the strip (markdown, plain text, CSV,
    a diagram, code): the code-only gate is gone from both the note and the
    render, not just one of them."""
    note = TABS[TABS.index("function docTabsNote(doc) {") :]
    note = note[: note.index("\n  }\n")]
    assert "if (!ids.includes(doc.id))" in note, "choosing a tab again must not move it"
    assert "MAX = 8" in TABS
    assert "docIsCodeFile" not in TABS


def test_the_strip_is_a_words_only_tabs_line_and_each_tab_closes_itself() -> None:
    """The x lives in each tab, so a tab closes without being opened first;
    the one Close file button that closed the open tab only is gone (replaced,
    not layered). The x is a Phosphor glyph in a span the tab holds, hidden
    from assistive tech: a button inside a `role="tab"` button is nested
    interaction, and a button beside the tabs is a child a tablist may not
    own (axe `aria-required-children`, measured on both shapes). The keyboard
    closes a tab with Delete, said on the tab with `aria-keyshortcuts`."""
    tag = re.search(r'<div id="doc-tabs"[^>]*>', HTML)
    assert tag and "tabs-line" in tag.group(0) and 'role="tablist"' in tag.group(0)
    assert "<i " not in HTML[tag.end() : HTML.index("</div>", tag.end())]
    assert "doc-tab-end" not in HTML and "doc-tab-end" not in TABS
    render = TABS[TABS.index("function docTabsRender() {") :]
    render = render[: render.index("\n  }\n")]
    assert '"doc-tab-x"' in render and '"ph ph-x"' in render
    assert 'x.setAttribute("aria-hidden", "true")' in render
    #: The x's tooltip names the file, and follows a rename as it is typed.
    named = TABS[TABS.index("function nameTab(tab, label) {") :]
    assert '.title = `Close ${label}`' in named[: named.index("\n  }\n")]
    assert "nameTab(tab, labelOf(" in render
    assert 'tab.setAttribute("aria-keyshortcuts", "Delete")' in render


def test_the_x_closes_without_opening_and_delete_closes_the_focused_tab() -> None:
    click = TABS[TABS.index("function onStripClick(event) {") :]
    click = click[: click.index("\n  }\n")]
    assert click.index('closest?.(".doc-tab-x")') < click.index("openDocument(id)"), (
        "the x of a tab that is not open must close it, not open it first"
    )
    key = TABS[TABS.index("function onStripKey(event) {") :]
    key = key[: key.index("\n  }\n")]
    assert '"Delete"' in key and "docTabsClose(" in key


def test_the_x_is_shown_on_the_open_tab_on_hover_and_focus_and_always_on_touch() -> None:
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    start = css.index(".doc-tabs-row {")
    block = css[start : css.index("\n/*", start)]
    assert "doc-tab-end" not in block
    assert re.search(r"\.doc-tab-x \{[^}]*opacity: 0;", block)
    assert re.search(r'\.doc-tab:is\(\[aria-selected="true"\], :hover, :focus-visible\) \.doc-tab-x \{[^}]*opacity: 1;', block)
    assert "@media (hover: none)" in block
    assert "!important" not in block
    #: WCAG 2.5.8: the x's box is at least 24px.
    assert re.search(r"\.doc-tab-x \{[^}]*width: max\(1\.5rem, 24px\);", block)


def test_the_unlisted_ids_are_dropped_not_offered() -> None:
    """A deleted file's id is pruned against the list on every render, and a
    tab holds the id only: no title or text is stored in the browser."""
    assert "docs.some((d) => d.id === id)" in TABS
    assert "JSON.stringify(ids" in TABS
