"""Source text: a node stub cannot lay a page out, so the shipped functions run over fakes that record the reads.

A redraw of the Notes list leaves the reader where they were.

A tester, 390px: Save changes threw the list to its top. On a phone, reading `innerWidth`
lays the page out, and a layout taken while the list is empty clamps the scroll to 0.
"""

import shutil
import subprocess

import pytest

from tests._app_js import app_js_text


def _source(js: str, start: str, end: str) -> str:
    at = js.index(start)
    return js[at : js.index(end, at) + len(end)]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_window_size_is_read_before_the_list_is_emptied():
    js = app_js_text()
    screenful = _source(js, "noteWindow.screenful = ", ";\n")
    reset = _source(js, "function resetNoteList(list) {", "\n}\n")
    draw = _source(js, "function renderWindowed(", "\n}\n")
    script = f"""
const reads = [];
let rows = 3;
const list = {{ querySelectorAll: () => [], replaceChildren: () => {{ rows = 0; }}, removeAttribute() {{}} }};
for (const key of ["innerWidth", "innerHeight"]) Object.defineProperty(globalThis, key, {{ get: () => (reads.push(rows), 800) }});
const windowRows = () => ({{ add() {{}}, fill() {{}}, stop() {{}} }});
windowRows.firstScreenful = () => 4;
const noteWindow = {{ heights: new Map() }};
const noteEngine = {{}};
const appState = {{ get: () => null }};
const NOTE_WINDOW = {{ first: 12, run: 50 }};
const listedNoteIds = () => [];
const notesScroller = () => null, noteSearch = "", scrollEdgeLastState = new Map();
let rowEnterIds, rowEnterTimer, notesViewMode = "cards";
{screenful}{reset}{draw}
resetNoteList(list);
renderWindowed(list, [], () => null, {{ keep: new Set() }});
console.log(reads.length > 0 && reads.every((n) => n === 3));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "true"
