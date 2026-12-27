"""Source text: how often a browser styles a page cannot be asserted in node, so the rules that spare it are held here. A press on
Text size styles the page once, and not the cards nobody can see (L-general-8555).

At 4x CPU on 3,000 notes, Settings on Appearance with every fold open (1920x1080), the press took 865 to 1,070 ms over the
Library and 660 to 725 with these; over Notes 990 to 1,040, then 866."""

from __future__ import annotations

import re
import shutil

import pytest

from tests._app_js import frontend_text
from tests._css_paths import css_text
from tests._js_run import JS, function, run

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@needs_node
def test_a_setting_pressed_rests_the_rows_off_screen_until_the_window_closes():
    late = (JS / "notes-list-view-late.js").read_text(encoding="utf-8")
    source = function("notes-list-view-late.js", "windowRows.lead") + "\n" + "\n".join(re.findall(r"^windowRows\.lead\.\w+ = .+;$", late, re.M))
    stands = """const windowRows = {}, root = { up: true, checkVisibility() { return this.up; } };
    let eye, open = false; const next = [], afterFrames = (fn) => next.push(fn);
    const document = { body: { classList: { contains: (name) => name === "settings-open" && open } } };
    class IntersectionObserver { constructor(f) { eye = f; } observe() {} unobserve() {} disconnect() {} }"""
    body = """
    const rows = [0, 1, 2, 3, 4, 5].map((i) => ({ i, tabIndex: -1, isConnected: true,
      style: { contentVisibility: "", removeProperty() { this.contentVisibility = ""; } } }));
    const held = () => rows.filter((r) => r.style.contentVisibility === "hidden").map((r) => r.i);
    const say = (to) => eye(rows.map((r) => ({ target: r, isIntersecting: r.i <= to })));
    const list = windowRows.lead(new Map(), () => false, root);
    list.see(new Set(rows));
    say(1);
    windowRows.lead.rest(); //: the Appearance panel, with the page in use beside it
    const panel = held();
    open = true;
    windowRows.lead.rest();
    const pressed = held();
    list.wake(); //: the window's own observer reports after the change
    say(2); //: smaller text: one more row in view
    const under = held();
    open = false;
    windowRows.lead.back();
    const closed = held();
    while (next.length) next.shift()();
    const later = held();
    open = true;
    root.up = false;
    windowRows.lead.rest(); //: another tab's list is not touched
    const away = held();
    list.stop();
    return { panel, pressed, under, closed, later, away, left: windowRows.lead.all.size };"""
    assert run(source, stands, body) == {
        "panel": [],
        "pressed": [2, 3, 4, 5],
        "under": [3, 4, 5],
        "closed": [5],
        "later": [],
        "away": [],
        "left": 0,
    }


@needs_node
def test_a_new_text_size_moves_neither_height_the_pane_is_told():
    """In px both changed with the text, and an inherited property written on the pane styled all of it a second time in the
    same frame (1,802 elements, 200 ms). The `stick` job is inside a closure, so its text is cut out and run."""
    text = (JS / "settings-controls-panes.js").read_text(encoding="utf-8")
    source = re.search(r"    const stick = \{\n.*?\n    \};\n", text, re.S).group(0) + re.search(r"^  const remPx = .+;$", text, re.M).group(0)
    stands = """let rem = 16, watched = null, sticky = "sticky"; const wrote = [], tabs = () => [], aim = () => null;
    const dock = { get offsetHeight() { return Math.round(3 * rem); } }, nav = { get offsetHeight() { return 2 * rem; } };
    const box = { querySelector: () => dock }, document = { documentElement: "root" };
    const getComputedStyle = (el) => (el === "root" ? { fontSize: `${rem}px` } : { position: sticky });
    const observeSize = () => {}; observeSize.vars = (el, sizes) => wrote.push(Object.values(sizes).join(" "));"""
    body = """for (const size of [16, 14, 18]) { rem = size; stick.write(stick.read()); }
    sticky = "static"; stick.write(stick.read()); return wrote;"""
    assert run(source, stands, body) == ["3rem 5rem", "3rem 5rem", "3rem 5rem", "0rem 2rem"]


def test_the_heads_width_is_read_by_the_row_beside_it_alone():
    """Source text: which elements a property restyles needs a browser; the declaration that stops it needs only the sheet."""
    css = css_text()
    assert '@property --pane-head-w { syntax: "*"; inherits: false; }' in css
    uses = [m.start() for m in re.finditer(r"var\(--pane-head-w\)", css)]
    assert uses and all("--pane-head-w: inherit;" in css[at - 120 : at] for at in uses)


def test_the_library_has_its_resting_rows_from_the_first_draw():
    """Source text, the bundle's list: the file came with another bundle, so a Library opened first drew its cards without
    them, and neither this nor the way back to the Library was any faster until the cards were drawn again."""
    first = next(line for line in frontend_text("lazy-entries.js").splitlines() if line.startswith("  libraryList: ["))
    assert first.index("/js/notes-list-view-late.js") < first.index("/js/library-render.js")
