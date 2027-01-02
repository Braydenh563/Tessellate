"""Source text: the list's first paint needs a browser, so the count function runs in node
and only its one call site is read from the source.

L-general-780: the Notes list's first draw builds one screenful of cards, not a flat
twelve, so the first style and layout of the pane pays only for what can be seen.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text, frontend_text
from tests._css_paths import css_text
from tests._js_run import function, run


def _lead() -> str:
    """The function and the set of lists it keeps, which stands beside it."""
    return function("notes-list-view-late.js", "windowRows.lead") + "\nwindowRows.lead.all = new Set();"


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
    const listedNoteIds = () => [], noteEngine = { jumpId: null }, noteWindow = { screenful() {} }, appState = { get: () => 4 };
    const scrollEdgeLastState = { get: () => scrolled }, notesScroller = () => ({});
    const list = { querySelectorAll: () => [1, 2, 3].map((id) => ({ dataset: { id } })), replaceChildren() {}, removeAttribute() {} };
    const draw = () => { return [...resetNoteList(list)]; };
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
        "same": rows,
        "typed": [4],  # the open note's row is still built
        "again": rows,
        "below": rows,  # scrolled down, the reader's rows stay
    }
    assert "i < noteWindow.first || keep.has(item[0].id)" in function("notes-list.js", "renderWindowed")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_list_comes_back_as_the_rows_that_were_on_screen():
    """Every row the window had built (15 at the top, 40 after a scroll, where 8 fit) was styled in the frame of the next
    press on Notes: 416 ms a click at 4x CPU after a scroll, 232 with this. The rows off screen keep their place and skip
    their contents, wherever the list was left; a row the reader is in, or one not reported yet, never does."""
    body = """
    const rows = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => ({ i, tabIndex: i === 5 ? 0 : -1, isConnected: true,
      style: { contentVisibility: "", removeProperty() { this.contentVisibility = ""; } } }));
    const held = () => rows.filter((r) => r.style.contentVisibility === "hidden").map((r) => r.i);
    const say = (from, to) => eye(rows.slice(0, 7).map((r) => ({ target: r, isIntersecting: r.i >= from && r.i <= to })));
    const ahead = windowRows.lead(new Map(rows.map((r) => [r, r])), (r) => r.i === 4, root);
    ahead.see(rows);
    say(2, 3); //: scrolled: rows 2 and 3 on screen, 7 not reported yet
    root.up = false;
    say(9, 9); //: hidden, nothing meets the window: not news
    ahead.hide(new Set(rows));
    const away = held();
    root.up = true;
    ahead.show(rows[6]); //: a row asked for is let go, and only that one
    const asked = held();
    say(1, 3); //: back in a taller window: the row now in view is shown at once
    const back = held();
    ahead.wake();
    return [away, asked, back, held()];"""
    stands = """const windowRows = {}, root = { up: true, checkVisibility() { return this.up; } };
    let eye; const afterFrames = () => {}, document = { body: { classList: { contains: () => false } } };
    class IntersectionObserver { constructor(f) { eye = f; } observe() {} unobserve() {} disconnect() {} }"""
    source = _lead()
    assert run(source, stands, body) == [[0, 1, 6], [0, 1], [0], []]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_library_comes_back_as_the_cards_that_were_on_screen():
    """`content-visibility: auto` draws every card within 3,000px of the window, so a press on Library drew 460 elements
    nobody saw (144 ms at 4x CPU, 104 without). No window keeps those cards: the same rule hears from its own observer
    that the grid went and came back, and the scroller staying up under another part of the page is not news of it."""
    body = """
    const rows = [0, 1, 2, 3, 4, 5].map((i) => ({ i, tabIndex: i === 5 ? 0 : -1, isConnected: true,
      style: { contentVisibility: "", removeProperty() { this.contentVisibility = ""; } } }));
    const held = () => rows.filter((r) => r.style.contentVisibility === "hidden").map((r) => r.i);
    const say = (to) => eye(rows.map((r) => ({ target: r, isIntersecting: r.i <= to })));
    const ahead = windowRows.lead(null, () => false, root, grid);
    for (const row of rows) ahead.see([row]);
    say(1);
    const drawn = held();
    grid.up = false;
    say(-1);
    const away = held();
    grid.up = true;
    say(1); //: back: two a frame, from the top
    return [drawn, away, held()];"""
    stands = """const windowRows = {}, side = () => ({ up: true, checkVisibility() { return this.up; } }), root = side(), grid = side();
    let eye; const afterFrames = () => {}, document = { body: { classList: { contains: () => false } } };
    class IntersectionObserver { constructor(f) { eye = f; } observe() {} unobserve() {} disconnect() {} }"""
    source = _lead()
    assert run(source, stands, body) == [[], [2, 3, 4], [4]]
    draw = frontend_text("library-render.js").split("renderLibrary.lead?.stop();", 1)[1][:1600]
    assert "nearestScrollParent(grid), grid)" in draw and "renderLibrary.lead?.see([card]);" in draw


def test_a_row_looked_up_lets_go_of_that_row_alone():
    """Notes looks up its current row as it arrives; the lookup used to let go of every held row in the press."""
    js = app_js_text()
    assert "return ahead?.show(el), el;" in js[js.index("function rowFor(key)") :][:400]
    assert "contain-intrinsic-height: auto" in css_text().split("#entry-list > li {", 1)[1][:80]
