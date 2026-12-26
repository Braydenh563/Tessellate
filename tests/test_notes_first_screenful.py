"""Source text: the list's first paint needs a browser, so the count function runs in node
and only its one call site is read from the source.

L-general-780: the Notes list's first draw builds one screenful of cards, not a flat
twelve, so the first style and layout of the pane pays only for what can be seen.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text
from tests._js_run import function, run


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_first_draw_builds_a_screenful():
    js = app_js_text()
    start = js.index("windowRows.firstScreenful = ")
    source = js[start : js.index("\n};\n", start) + 4]
    cases = [("cards", 1440, 900), ("cards", 390, 844), ("cards", 2560, 1440), ("rows", 1440, 900), ("cards", 390, 300)]
    script = f"const windowRows={{}};{source}console.log(JSON.stringify({json.dumps(cases)}.map(c=>windowRows.firstScreenful(...c, 12))))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [8, 4, 12, 12, 2]
    assert "windowRows.firstScreenful(notesViewMode, innerWidth, innerHeight, NOTE_WINDOW.first)" in js


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_other_words_in_the_search_box_draw_a_screenful_not_every_row_built_before():
    """Each letter built the 15 or so rows of the last list again in one frame: 265 ms at 4x CPU, 155 as a first draw."""
    stands = """
    let noteSearch = "", rowEnterIds, rowEnterTimer = 0, scrolled = false;
    const listedNoteIds = () => [], noteEngine = { jumpId: null }, appState = { get: () => 4 };
    const scrollEdgeLastState = { get: () => scrolled }, notesScroller = () => ({});
    const list = { querySelectorAll: () => [1, 2, 3].map((id) => ({ dataset: { id } })), replaceChildren() {} };
    const draw = () => { const keep = resetNoteList(list); return [[...keep], keep.lead]; };
    """
    body = """
    clearTimeout(rowEnterTimer);
    draw();
    const same = draw();
    noteSearch = "g";
    const typed = draw(), again = draw();
    noteSearch = "ga"; scrolled = true;
    const below = draw();
    clearTimeout(rowEnterTimer);
    return { same, typed, again, below };"""
    rows = [1, 2, 3, 4]
    assert run(function("notes-list-view.js", "resetNoteList"), stands, body) == {
        "same": [rows, False],
        "typed": [[4], True],  # the open note's row is still built
        "again": [rows, False],
        "below": [rows, False],  # scrolled down, the reader's rows stay
    }
    assert "(keep.lead && i < first) || keep.has(item[0].id)" in function("notes-list.js", "renderWindowed")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_list_left_at_its_top_shows_a_screenful_first_when_it_comes_back():
    """Every row the window had built (15, where 8 fit) was styled in the frame of the next press on Notes: 157 ms held
    at 4x CPU, 135 with this. The rows wait where they are, and a row the reader is in never does."""
    body = """
    const rows = [0, 1, 2, 3, 4, 5].map((i) => ({ i, tabIndex: i === 5 ? 0 : -1,
      style: { display: "", removeProperty() { this.display = ""; } } }));
    const shown = () => rows.filter((r) => !r.style.display).map((r) => r.i);
    const ahead = windowRows.lead(new Map(rows.map((r) => [r, r])), (r) => r.i === 4);
    ahead.hide(new Set(rows), 1);
    const left = shown();
    ahead.wake();
    const back = shown();
    frame();
    const next = shown();
    ahead.show(Infinity);
    return [left, back, next, shown()];"""
    stands = "const windowRows = {}; let frame; const afterFrames = (f) => (frame = f);"
    source = function("notes-list-view-late.js", "windowRows.lead")
    assert run(source, stands, body) == [[0, 4, 5], [0, 4, 5], [0, 1, 2, 4, 5], [0, 1, 2, 3, 4, 5]]
    assert "windowRows.lead?.(info, o.stays))?.hide(live, o.lead())" in app_js_text()
