"""Source text: the key's surface is CSS and canvas chrome, with no browser in the suite; the slide itself runs in node below.

The map's key, opened (owner, 2026-12-22): one compact surface, and the map steps aside for it.

Measured in the app with 42 notes in 12 categories (`legend.js`, session scratch): at 1000x573 the key was three loose
rows with "Fewer" in a box of its own and notes under it; now 672x131, the map slides up 44px at the same zoom, no note
lies under it, and Fewer gives back the exact view; at 1440x900 672x136 and 38px. On a map of 200 that fills its frame
it gives up the fewest it can (4 of 200 behind the key at 1440x900).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KEY = (ROOT / "frontend/js/graph-canvas-key.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/graph-lazy.css").read_text(encoding="utf-8")


def _function(name: str) -> str:
    start = KEY.index(f"  function {name}(")
    return KEY[start : KEY.index("\n  }\n", start) + 5]


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


ROOM = "{ left: 0, right: 1000, top: 50, bottom: 500 }"


def test_the_map_goes_up_only_as_far_as_the_covered_notes_need() -> None:
    out = _run(
        _function("gcKeyLift")
        + f"""
        const key = {{ left: 10, right: 600, top: 400 }}, room = {ROOM}, dot = (x, y) => ({{ x, y, r: 5 }});
        console.log(JSON.stringify([
          gcKeyLift([dot(100, 200), dot(800, 480)], key, room),
          gcKeyLift([dot(100, 200), dot(200, 420), dot(300, 455)], key, room),
          gcKeyLift([dot(100, 60), dot(120, 60), dot(140, 60), dot(200, 410), dot(300, 470)], key, room),
          gcKeyLift([dot(100, 60), dot(200, 470), dot(300, 480), dot(5000, 60)], key, room),
        ]));
        """
    )
    assert out[0] == 0, "nothing under it, so nothing moves"
    assert out[1] == 60, "the lowest covered note stands clear, and no further"
    assert out[2] == 0, "a full map: clearing one of the two would push three out at the top"
    assert out[3] == 85, "two cleared for one lost; a note already out of sight counts for nothing"


SLIDE = """
const moves = [];
const d3 = { zoomIdentity: { translate: (x, y) => ({ scale: (k) => ({ x, y, k }) }) } };
const s = { size: "full", zoom: {}, svg: {}, dims: { w: 1000, h: 500 }, transform: { x: 0, y: 0, k: 1 }, nodes: [{ x: 200, y: 460, r: 5 }], canvas: { getBoundingClientRect: () => ({ left: 0, top: 0 }) } };
const GC = { GC_FIT_GAP: 4, gcVisibleAtTime: () => true, gcFitInsets: () => ({ top: 50 }) }, gcTab = s, GC_KEY_MS = 260;
const document = { querySelector: () => ({ getBoundingClientRect: () => ({ left: 10, right: 600, top: 400 }) }) };
const graphGlide = (svg, zoom, method, [to]) => { moves.push([to.x, to.y, to.k]); s.transform = to; return { on: (names, run) => run() }; };
"""


def test_fewer_gives_back_the_view_and_a_view_the_person_moved_is_theirs() -> None:
    out = _run(
        SLIDE
        + _function("gcKeyLift")
        + _function("gcKeySlide")
        + _function("gcKeyRest")
        + """
        gcKeySlide(true); const open = { ...s.transform };
        gcKeySlide(true); const again = moves.length;
        gcKeySlide(false); const shut = { ...s.transform };
        gcKeySlide(true); s.transform = { x: 30, y: 9, k: 2 }; s.userZoomed = true; gcKeySlide(false);
        const panned = { ...s.transform }; gcKeySlide(true); const left = { ...s.transform };
        s.userZoomed = false; s.transform = { x: 0, y: 0, k: 1 }; s.keyView = null; gcKeySlide(true);
        s.transform = { x: 0, y: -10, k: 1 }; gcKeyRest(s); const refit = { ...s.transform }; gcKeySlide(false);
        console.log(JSON.stringify({ open, again, shut, panned, left, refit, end: s.transform }));
        """
    )
    assert out["open"] == {"x": 0, "y": -69, "k": 1}, "up, at the same zoom"
    assert out["again"] == 1, "drawn again while open, it stays"
    assert out["shut"] == {"x": 0, "y": 0, "k": 1}
    assert out["panned"] == out["left"] == {"x": 30, "y": 9, "k": 2}, "theirs both ways"
    assert out["refit"]["y"] == -69 and out["end"] == {"x": 0, "y": -10, "k": 1}, "a map framed again under the open key slides from its new frame"


def test_the_slide_is_one_step_with_less_motion_and_the_options_panel_moves_nothing() -> None:
    minimap = (ROOT / "frontend/js/graph-minimap.js").read_text(encoding="utf-8")
    assert "graphGlide(s.svg, s.zoom" in _function("gcKeySlide") and "if (ms <= 0) return trans.call(" in minimap
    motion = (ROOT / "frontend/js/graph-canvas-motion.js").read_text(encoding="utf-8")
    overlays = motion[motion.index("const GC_FIT_OVERLAYS = [") :][:400]
    assert "graph-options" not in overlays[: overlays.index("];")] and "graph-legend-key" not in overlays[: overlays.index("];")]
    assert '".legend-open > .graph-legend-key"' in motion, "names keep out from under the open key"


def test_every_broken_line_on_the_map_is_named_in_its_own_dash() -> None:
    """A reply's dashed line stood on the map and the key did not say what it was."""
    canvas = (ROOT / "frontend/js/graph-canvas.js").read_text(encoding="utf-8")
    styles = canvas[canvas.index("const GC_EDGE_STYLES = {") :]
    styles = styles[: styles.index("\n  };")]
    dashed = set(re.findall(r"(\w+): \{[^}]*dash: \[", styles)) - {"similar"}
    broken = KEY[KEY.index("const GC_KEY_BROKEN = [") :]
    named = set(re.findall(r'\["(\w+)", "', broken[: broken.index("];")]))
    assert named == dashed
    assert "GC.gcEdgeStyle(edge)" in _function("gcLegendEdgeKey"), "the swatch is the map's own dash and ink"


def test_the_open_key_is_one_surface_with_its_button_inside() -> None:
    page = (ROOT / "frontend/surfaces/graph.html").read_text(encoding="utf-8")
    key = page[page.index('<div class="graph-legend-key">') :]
    key = key[: key.index("</div>\n      </div>")]
    assert 'id="graph-legend"' in key and 'id="graph-legend-more"' in key
    surface = CSS[CSS.index(".legend-open > .graph-legend-key {") :]
    assert "background: var(--modal-bg-opaque)" in surface[: surface.index("}")]
    grid = CSS[CSS.index(".legend-open #graph-legend {") :]
    assert "display: grid" in grid[: grid.index("}")] and "gap: var(--space-1) var(--space-2)" in grid[: grid.index("}")]
    facts = CSS[CSS.index(".legend-open .legend-facts {") :]
    assert "grid-column: 1 / -1" in facts[: facts.index("}")]
    row = CSS[CSS.index(".graph-legend-row.legend-open {") :]
    assert "background: transparent" in row[: row.index("}")], "one box, not a box beside a box"
    assert ".graph-legend-row #graph-legend {" not in "".join(re.findall(r"@media [^{]*coarse[^{]*\{.*?\n\}", CSS, re.S)), "a phone folds as a laptop does"
    edge = CSS[CSS.index(".legend-open .legend-edge-key {") :]
    assert "min-width: 0" in edge[: edge.index("}")], "the kinds of line wrap inside a phone's key"


def test_a_category_says_how_many_notes_it_holds() -> None:
    legend = (ROOT / "frontend/js/graph-canvas-legend.js").read_text(encoding="utf-8")
    assert "counts.get(category) || 0" in legend and "counts.get(key) || 0" in legend
    assert ".graph-legend-row:not(.legend-open) .legend-count:not(.is-said) {" in CSS
    start = legend.index("  function gcLegendFill(")
    out = _run(
        "const document = { createElement: () => ({}) };"
        + legend[start : legend.index("\n  }\n", start) + 5].replace("dot.style.background = dotColour;", "")
        + """
        const say = (...rest) => { const got = []; gcLegendFill({ dataset: {}, append: (...a) => got.push(...a) }, "", ...rest); return got.filter((x) => x.textContent).map((x) => [x.className, x.textContent]); };
        console.log(JSON.stringify([say("Roses (17)"), say("Year (2)", 3, false), say("Link")]));
        """
    )
    assert out[0] == [["legend-name", "Roses"], ["legend-count is-said", "17"]], "a found group's number is never cut off with its name"
    assert out[1] == [["legend-name", "Year (2)"], ["legend-count", "3"]] and out[2] == [["legend-name", "Link"]]


def test_a_press_on_an_entry_keeps_the_keyboard_on_it() -> None:
    """The key is drawn again on every press; the keyboard was left on the page's body, back before the first control."""
    legend = (ROOT / "frontend/js/graph-canvas-legend.js").read_text(encoding="utf-8")
    start = legend.index("  const gcLegendWord = ")
    rove = legend[start : legend.index("\n  }\n", start) + 5]
    out = _run(
        "const document = { body: { id: 'body' } }; document.activeElement = document.body;"
        + rove
        + """
        const item = (name) => ({ name, tabIndex: 9, querySelector: () => ({ textContent: name }), focus() { document.activeElement = this; } });
        const items = [item("Garden"), item("Work")];
        const legend = { dataset: { held: "Work", roved: "1" }, querySelectorAll: () => items };
        graphLegendRove(legend); const after = [document.activeElement.name, ...items.map((i) => i.tabIndex), "held" in legend.dataset];
        document.activeElement = document.body; graphLegendRove(legend);
        console.log(JSON.stringify([after, document.activeElement.id, items.map((i) => i.tabIndex)]));
        """
    )
    assert out == [["Work", -1, 0, False], "body", [0, -1]], "only a press on an entry takes the focus back"
