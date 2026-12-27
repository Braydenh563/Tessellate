"""Source text: the functions are cut from the scripts and run in node; the whole canvas needs a browser.

Every fitted layout keeps a clear band inside the map's edge.

The owner, 2026-12-26: "the graph goes too close to the edges" (2000x1010, force: a dot 25 px from the left edge,
others 35 px from the right, while the dock gave the top 60), and before that "the timeline graph view is a little too
close", "same with other views like the tree". Measured on 75 notes, nearest dot or name to a side, before and after:
force at 1920x1080 41 to 81, timeline's names 10 to 52, radial at 390x844 5 to 21, the tree at 1366x768 from 7 notes
off the map to none. The real functions run here in node.
"""

import json
import shutil
import subprocess

import pytest
from tests._app_js import with_pieces
from tests._js_scope import canvas_text
from tests._repo_files import ROOT
from tests.test_graph_tree_wrap_l100 import _run as tree_wrap

JS = canvas_text()
GRAPH = with_pieces("graph.js")
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _node(script: str):
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


def _insets(width: int, height: int, layout: str) -> dict:
    code = JS[JS.index("const GC_FIT_OVERLAYS = [") : JS.index("function gcRefitForPanels(")]
    page = {"#graph-card > .graph-overlay > .dock": [8, 6, width - 8, 54]}
    return _node(f"""
const page = {json.dumps(page)};
const rect = ([left, top, right, bottom]) => ({{ left, top, right, bottom, width: right - left, height: bottom - top }});
const document = {{ querySelector: (q) => page[q] ? {{ hidden: false, getClientRects: () => [1], getBoundingClientRect: () => rect(page[q]) }} : null }};
const s = {{ size: "full", layoutKind: "{layout}", dims: {{ w: {width}, h: {height} }}, canvas: {{ getBoundingClientRect: () => rect([0, 0, {width}, {height}]) }} }};
let gcTab = s;
{code}
const ins = gcFitInsets(s);
console.log(JSON.stringify({{ ...ins, room: s.fitRoom, band: gcFitInsets(s, true) }}));
""")


@pytest.mark.parametrize("size", [(1982, 910), (1348, 669), (362, 698)])
def test_the_band_is_even_left_and_right_and_never_thin(size):
    got = _insets(*size, "force")
    assert got["left"] == got["right"] == got["bottom"] == got["room"]
    assert got["room"] >= max(16, 0.04 * min(size))
    #: Past the dock as well, and the same for a tree's frame.
    assert got["top"] >= 54 + got["room"] / 2
    assert got["band"]["left"] == got["left"] and got["band"]["top"] == got["top"]


def test_a_filled_shape_takes_half_the_band():
    whole, tiles = _insets(1348, 669, "force"), _insets(1348, 669, "treemap")
    assert tiles["left"] == whole["left"] / 2


def test_the_map_of_meaning_is_balanced_on_its_plates_as_a_radial_is():
    """Its topic plates stand outside the dots' box: at 1920x1080 one was 4 px under the dock."""
    start = GRAPH.index("\nfunction frameTree(")
    frame = GRAPH[start : GRAPH.index("\n}\n", start) + 2]
    start = GRAPH.index("\nfunction frameByLayout(")
    frame += GRAPH[start : GRAPH.index("\n}\n", start) + 2]
    start = GRAPH.index("\nfunction graphMinimapFinite(")
    finite = GRAPH[start : GRAPH.index("\n}\n", start) + 2]
    got = _node(f"""
{finite}
{frame}
const svg = {{ interrupt() {{ return this; }}, call() {{ return this; }} }};
const graphZoomFloor = () => {{}}, gcRequestDraw = () => {{}};
const gcFitInsets = () => ({{ left: 0, right: 0, top: 0, bottom: 0 }});
const GraphCanvasKit = {{ gcTreeNameWidth: () => 0, gcSayPart() {{}} }};
const gcLayouts = {{ treeWrap: {{ fit: (both) => both }} }};
const d3 = {{ zoomIdentity: {{ translate: (x, y) => ({{ scale: (k) => ({{ x, y, k }}) }}) }} }};
const nodes = [{{ x: 0, y: 0, depth: 0 }}, {{ x: 300, y: 200, depth: 1 }}];
let gcTab;
const graphGlide = () => ({{ on: (what, then) => what === "end" && then() }});
const run = (tree, radial, instant = true) => {{
  gcTab = {{ svg, tree }};
  frameTree(svg, {{ transform: null }}, nodes, 1000, 700, radial, false, instant);
  return gcTab.fitCheck;
}};
const both = (tree, radial) => [run(tree, radial), run(tree, radial, false)];
console.log(JSON.stringify({{ map: both({{ map: true }}, false), radial: both({{}}, true), tree: both({{}}, false) }}));
""")
    #: At once, and when the camera has arrived (L-graph-93: a radial took 67% of the height on its dots alone).
    assert got == {"map": [2, 2], "radial": [2, 2], "tree": [0, 0]}


def test_a_tree_that_just_misses_evens_its_columns_instead_of_running_off():
    """75 notes in seven categories, 17 in the largest, on what 1366x768 leaves: whole at 0.4 or more is 1,300 units
    tall at the most; the rows cap alone made it 1,600 and the first and last categories stood off the map."""
    room = (1112, 527)
    script = "run2([17,12,10,9,11,9,7], %d, %d)" % room
    body = """(() => { globalThis.run2 = (sizes, W, H) => {
      const root = { id: 'r', kids: sizes.map((n, c) => ({ id: 'c' + c, kids: Array.from({ length: n }, (_, i) => ({ id: c + ':' + i, kids: [] })) })) };
      const laid = d3.hierarchy(root, (d) => d.kids);
      gcLayouts.treeWrap.layout(laid, W, H, 34, 235);
      const at = laid.leaves().map((p) => [Math.round(p.x), Math.round(p.y)]);
      const ys = at.map((p) => p[0]);
      return { tall: Math.max(...ys) - Math.min(...ys) + 80, spots: new Set(at.map(String)).size };
    }; })()"""
    got = tree_wrap(f"({body}, {script})")
    assert (room[1] - 20) / got["tall"] >= 0.4, got
    assert got["spots"] == 75, got


def test_the_sentence_under_the_map_of_meaning_is_not_moved_by_a_wider_layer():
    """At 390x844 it was drawn 55 px left and 110 px up, over the dots: a layer painted wider than the map starts
    `paintPad` outside it, and the sentence was set from the layer's own corner."""
    text = (ROOT / "frontend" / "js" / "graph-canvas-regions.js").read_text(encoding="utf-8")
    end = text.index("\n  }\n", text.index("  function gcNoticeBase(")) + 4
    code = text[text.index("  function gcSeatTopicPlates(") : end]
    got = _node(f"""
const seen = [];
let at = null;
const ctx = new Proxy({{ measureText: () => ({{ width: 100 }}), setTransform: (...a) => {{ at = a; }},
  fillText: (t, x, y) => seen.push([t, at[4] + x, at[5] + y]) }},
  {{ get: (o, k) => k in o ? o[k] : () => {{}}, set: () => true }});
const GC = {{ s: {{ gcTokens: {{ font: "x" }} }}, gcOverlayBoxes: () => [] }};
{code}
const run = (paintPad) => {{
  seen.length = 0;
  gcDrawMeaningNames(ctx, {{ size: "full", tree: {{ map: true, source: "words", clusters: [] }}, nodes: [],
    dims: {{ w: 362, h: 698 }}, dpr: 1, paintPad, transform: {{ x: 0, y: 0, k: 1 }} }}, 1);
  return seen.at(-1);
}};
console.log(JSON.stringify([run(null), run({{ x: 55, y: 110 }})]));
""")
    assert got[1][1] - got[0][1] == 55 and got[1][2] - got[0][2] == 110, got


def test_the_last_look_leaves_a_map_that_stands_clear_and_moves_one_that_does_not():
    """The owner, 2026-12-23: opening "zooms out a little and goes back a couple of times". 75 notes at 1366x768 were
    shown at 0.778, then at 0.730 when they came to rest; now at 0.740 and 0.733."""
    start = JS.index("function gcStands(")
    code = JS[start : JS.index("\n}\n", start) + 2]
    got = _node(f"""
{code}
const at = (k, x, y) => ({{ k, applyX: (v) => v * k + x, applyY: (v) => v * k + y }});
const box = {{ minX: 0, maxX: 1000, minY: 0, maxY: 400 }};
const none = {{ left: 0, right: 0, top: 0, bottom: 0 }};
const insets = {{ left: 30, right: 30, top: 70, bottom: 60 }};
const stands = (y, passes, k = 1, over = none) =>
  gcStands(box, over, insets, {{ transform: at(1, 100, y), dims: {{ w: 1200, h: 520 }}, fitRoom: 30 }}, passes, k);
console.log(JSON.stringify([stands(60, 0), stands(60, 1), stands(50, 0), stands(60, 0, 1.2), stands(60, 0, 1, {{ ...none, top: 8 }})]));
""")
    #: Ten pixels into the band stands; an earlier look, one past half the band, a map far too small and a name past it do not.
    assert got == [True, False, False, False, False]
