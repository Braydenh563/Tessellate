"""Three faults blind testers found in Live view (L-documents-10900 to 10902):
Up or Ctrl+A showed the properties as raw front matter, a table's column
handles stood over the sentence above it, and the word list stayed where the
caret had been."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

DOC = "---\nstatus: draft\n---\n# One\n"
START = DOC.index("# One")


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _block(source: str, opening: str, closing: str) -> str:
    start = source.index(opening)
    return source[start : source.index(closing, start) + len(closing)]


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _filter(tr: str):
    """The Live transaction filter run over one stand-in transaction."""
    code = _block(_js("documents-live-table.js"), "docLiveExtensions.properties = ", "\n  });\n")
    return _node(f"""
const docLiveExtensions = {{}}, docStr = (d) => d.text, DOC = {json.dumps(DOC)};
const docFrontmatterParse = {{ bodyStart: () => {START} }};
{code}
const range = (anchor, head) => ({{ anchor, head, from: Math.min(anchor, head) }});
const CM = {{ state: {{ EditorState: {{ transactionFilter: {{ of: (f) => f }} }},
  EditorSelection: {{ range, create: (ranges, mainIndex) => ({{ ranges, mainIndex }}) }} }} }};
const make = (event, from, selection, changedFrom) => ({{
  selection, docChanged: changedFrom != null, isUserEvent: (e) => event === e || event.startsWith(e + "."),
  startState: {{ doc: {{ text: DOC, sliceString: (a, b) => DOC.slice(a, b) }}, selection: {{ main: {{ from }} }} }},
  changes: {{ iterChangedRanges: (f) => f(changedFrom) }} }});
const tr = {tr};
const got = docLiveExtensions.properties(CM)(tr);
console.log(JSON.stringify(got === tr ? "kept" : got.length ? got[1].selection.ranges.map((r) => [r.anchor, r.head]) : "refused"));
""")


def test_the_caret_and_a_select_all_stop_at_the_body():
    up = f'make("select", {START}, {{ ranges: [range(3, 3)], mainIndex: 0 }})'
    every = f'make("select", {START}, {{ ranges: [range(0, {len(DOC)})], mainIndex: 0 }})'
    assert _filter(up) == [[START, START]]
    assert _filter(every) == [[START, len(DOC)]]
    assert _filter(f'make("select.search", {START}, {{ ranges: [range(3, 9)], mainIndex: 0 }})') == "kept"


def test_backspace_at_the_body_does_not_join_the_properties():
    assert _filter(f'make("delete.backward", {START}, undefined, {START - 1})') == "refused"
    assert _filter(f'make("delete.backward", {START + 3}, undefined, {START + 2})') == "kept"
    both = "[docLiveExtensions.properties(CM), docLiveExtensions(CM)]"
    assert both in _js("documents-view.js") and both in _js("documents-live-table.js")
    assert "properties(CM)" not in _js("documents-wiring.js")


def test_the_word_list_closes_when_the_caret_leaves_it():
    code = _block(_js("documents-complete.js"), "hideDocComplete.moved = ", "\n  };\n")
    assert _node(f"""
let closed = 0, at = 5, docCompleteBox = {{ selection: () => ({{ from: at }}) }};
const hideDocComplete = () => {{ closed += 1; }};
const renderDocComplete = {{ at: 5 }};
{code}
hideDocComplete.moved(); const typed = closed;
at = 9; hideDocComplete.moved();
console.log(JSON.stringify([typed, closed]));
""") == [0, 1]
    assert "window.hideDocComplete?.moved?.();" in _js("documents.js")


def test_the_column_handles_take_only_the_room_above_the_table():
    """Source text: the sizes are layout, measured in a browser; this holds the handles to them."""
    menu = _js("documents-tablemenu.js")
    assert "const high = inside ? 6 : Math.min(band, geo.room);" in menu
    assert "y: top, w: Math.max(8, c.w - shorten), h: high }" in menu


def test_a_kept_banner_leaves_the_toolbar_pressable():
    """Source text: where a toast lands is layout, measured at 390 (no control under it while typing)."""
    assert '...(page ? all(".dock-actions", page) : []),' in _js("toast-place.js")
