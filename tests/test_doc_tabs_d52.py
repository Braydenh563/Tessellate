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

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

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


def test_the_x_is_always_shown_and_full_strength_on_the_open_tab_hover_and_focus() -> None:
    """Intent moved (the design pass, 2026-12-22): a hidden x that kept its room left 40px holes between the names,
    and a tab gave no sign it could close. It is always drawn, touch included, and full strength where it matters."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    start = css.index(".doc-tabs-row {")
    block = css[start : css.index("\n/*", start)]
    assert "doc-tab-end" not in block
    rest = re.search(r"\.doc-tab-x \{[^}]*opacity: ([\d.]+);", block)
    assert rest and float(rest.group(1)) >= 0.6
    assert re.search(r'\.doc-tab:is\(\[aria-selected="true"\], :hover, :focus-visible\) \.doc-tab-x \{[^}]*opacity: 1;', block)
    assert "!important" not in block
    #: WCAG 2.5.8: the x's box is at least 24px.
    assert re.search(r"\.doc-tab-x \{[^}]*width: max\(1\.5rem, 24px\);", block)


def test_the_unlisted_ids_are_dropped_not_offered() -> None:
    """A deleted file's id is pruned against the list on every render, and a
    tab holds the id only: no title or text is stored in the browser."""
    assert "docs.some((d) => d.id === id)" in TABS
    assert "JSON.stringify(ids" in TABS


def test_closing_the_open_tab_shows_its_right_neighbour_else_the_left() -> None:
    """Blind tester: closing the open second tab of five showed the first.
    After the splice the neighbour on the right sits at the same index; only
    the last tab falls back to the one on its left."""
    close = TABS[TABS.index("function docTabsClose(id) {") :]
    close = close[: close.index("\n  }\n")]
    assert "ids[Math.min(at, ids.length - 1)]" in close
    assert "at - 1" not in close


def test_the_label_sits_at_the_start_and_the_x_at_the_end_so_a_click_on_the_label_never_closes() -> None:
    """A short tab ("x", 72px wide) centred its label, so the 24px x covered
    the tab's middle and a plain click closed it. The name takes the spare
    room (flex-grow) and the x stays at the end."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    start = css.index(".doc-tabs-row {")
    block = css[start : css.index("\n/*", start)]
    assert re.search(r"\.doc-tab-name \{[^}]*flex: 1 1 auto;[^}]*text-align: start;", block)
    assert re.search(r"\.doc-tabs-row \.doc-tab \{[^}]*justify-content: flex-start;", block)


def test_a_new_blank_page_has_its_tab_and_a_made_document_joins_the_strip() -> None:
    """A blank page makes no record until it is written in (decided, dog1-1025
    16), so its tab is a placeholder drawn from the page itself; the moment the
    record is made `doc-made` adds the real tab at the end, which the strip
    had missed (the made document was never announced)."""
    assert '"doc-made"' in TABS and "blankOpen" in TABS
    tpl = (JS / "documents-templates.js").read_text(encoding="utf-8")
    body = tpl[tpl.index("async function ensureDocumentExists() {") :]
    assert 'new CustomEvent("doc-made", { detail: doc })' in body[: body.index("\n  }\n")]


def test_the_status_bar_is_redrawn_when_the_page_goes_blank_and_on_every_file_type_sync() -> None:
    """Blind tester: a code file's "9 lines · 188 chars · JavaScript" stayed
    after a new Markdown page, and a new Python page showed the old type."""
    blank = DOCS[DOCS.index("function showNoDocument() {") :]
    assert "renderDocCounts();" in blank[: blank.index("\n  }\n")]
    kind = (JS / "documents-file-kind.js").read_text(encoding="utf-8")
    sync = kind[kind.index("function syncDocFileType({ prose = true } = {}) {") :]
    assert "renderDocCounts()" in sync[: sync.index("\n  }\n")]


def test_two_tabs_with_the_same_name_are_numbered_to_the_eye_and_the_reader():
    """L-documents-2081: two t.js tabs read the same; a repeat is numbered in its title and aria-label, and a rename clears it."""
    text = (ROOT / "frontend" / "js" / "documents-tabs.js").read_text(encoding="utf-8")
    assert '` (${labels.slice(0, shown.indexOf(id) + 1)' in text.replace("\n", "") or "of ${same.length}" in text
    assert 'tab.setAttribute("aria-label", numbered)' in text
    assert 'tab.removeAttribute("aria-label")' in text


def _render_with_focus(held: bool) -> str:
    """Run the app's `docTabsRender` in node over a small DOM; answers which tab holds the focus after it."""
    start = TABS.index("  function docTabsRender() {")
    end = TABS.index("\n  }\n", TABS.index("  function nameTab(", start)) + 5
    script = (
        """
const document = { activeElement: null, createElement: () => node() };
function node() {
  const kids = [], n = { dataset: {}, classList: { toggle() {} }, setAttribute() {}, removeAttribute() {}, append: (...k) => kids.push(...k), appendChild: (k) => kids.push(k),
    replaceChildren() { if (kids.includes(document.activeElement)) document.activeElement = null; kids.length = 0; }, contains: (k) => k !== null && kids.includes(k),
    querySelector: () => ({ getBoundingClientRect: () => ({ left: 0, right: 0 }) }), getBoundingClientRect: () => ({ left: 0, right: 100 }), scrollLeft: 0, focus() { document.activeElement = n; }, kids };
  return n;
}
const row = node(), strip = node();
const $ = (id) => (id === "doc-tabs-row" ? row : strip);
let docs = [{ id: 1 }, { id: 2 }], currentDoc = { id: 1 }, blankOpen = false;
const read = () => [1, 2], write = () => {}, labelOf = (id) => "d" + id;
"""
        + TABS[start:end]
        + f"\ndocTabsRender();\nif ({json.dumps(held)}) strip.kids[0].focus();\n"
        + "currentDoc = { id: 2 };\ndocTabsRender();\nconsole.log(document.activeElement ? document.activeElement.dataset.docId : 'none');\n"
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_arrows_keep_the_focus_in_the_strip_and_a_plain_open_does_not_take_it() -> None:
    """An arrow opens the tab it lands on, which redrew the strip under the focus: the second arrow, and Delete, went nowhere."""
    assert _render_with_focus(True) == "2"
    assert _render_with_focus(False) == "none"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_rename_or_a_delete_of_another_document_reaches_its_tab() -> None:
    """Renamed from its row's menu a document kept its old name on the tab, and a deleted one kept a tab that opened
    nothing, until some document was next opened. The whole file runs here; an unchanged list redraws no tab."""
    script = (
        """
const heard = {};
const observeSize = () => {};
const node = () => {
  const n = { getBoundingClientRect: () => ({ left: 0, right: 0 }), children: [], dataset: {}, textContent: "", classList: { toggle() {}, remove() {}, add() {} }, setAttribute() {}, removeAttribute() {}, addEventListener() {}, focus() {},
    append(...k) { n.children.push(...k); }, appendChild(k) { n.children.push(k); }, replaceChildren() { n.children.length = 0; }, contains: () => false,
    querySelector: (s) => n.children.find((k) => k.className === s.slice(1)) || node() };
  return n;
};
globalThis.document = { activeElement: null, createElement: node, addEventListener: (name, run) => (heard[name] = run) };
globalThis.window = globalThis;
const boxes = {};
globalThis.$ = (id) => (boxes[id] ||= Object.assign(node(), { value: "Open one" }));
const store = { "doc-tabs": "[1,2,3]" };
globalThis.prefs = { json: (k) => JSON.parse(store[k]), set: (k, v) => (store[k] = v) };
globalThis.docs = [{ id: 1, title: "One" }, { id: 2, title: "Two" }, { id: 3, title: "Open one" }];
globalThis.currentDoc = docs[2];
"""
        + TABS
        + """
const names = () => boxes["doc-tabs"].children.map((t) => t.children[0].textContent);
heard["doc-shown"]({ detail: currentDoc });
const out = [names()];
const first = boxes["doc-tabs"].children[0];
heard["docs-listed"]();
out.push(boxes["doc-tabs"].children[0] === first);
docs = docs.map((d) => (d.id === 1 ? { ...d, title: "Uno" } : d));
heard["docs-listed"]();
out.push(names());
docs = docs.filter((d) => d.id !== 2);
heard["docs-listed"]();
out.push(names());
console.log(JSON.stringify(out));
"""
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr[-900:]
    assert json.loads(result.stdout) == [["One", "Two", "Open one"], True, ["Uno", "Two", "Open one"], ["Uno", "Open one"]]
    listed = DOCS[DOCS.index("function renderDocList() {") :]
    assert 'new Event("docs-listed")' in listed[: listed.index("\n}\n")]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_open_documents_tab_is_scrolled_into_the_strip():
    """Bug hunt 2026-12-22: at 1024 and 390 the open document's tab stood past the strip's edge, so the strip named every
    file but the one being written; opened from the list it was hidden the same way."""
    start = TABS.index("  const openTabInView = {")
    job = TABS[start : TABS.index("\n  };\n", start) + 5]
    script = (
        "const tab = { x: 0, getBoundingClientRect: () => ({ left: tab.x - strip.scrollLeft, right: tab.x + 60 - strip.scrollLeft }) };"
        "const strip = { scrollLeft: 0, getBoundingClientRect: () => ({ left: 0, right: 100 }), querySelector: () => tab };"
        "const $ = () => strip;"
        + job
        + "const at = (x, from) => { tab.x = x; strip.scrollLeft = from; openTabInView.write(openTabInView.read()); return strip.scrollLeft; };"
        "console.log(JSON.stringify([at(200, 0), at(0, 160), at(20, 0)]));"
    )
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout) == [160, 0, 0], "past the right edge, past the left, and already in view"
    assert "observeSize(strip, openTabInView);" in TABS, "a narrower window looks again"
    render = TABS[TABS.index("function docTabsRender() {") :]
    assert "openTabInView.write(openTabInView.read());" in render[: render.index("\n  }\n")]
