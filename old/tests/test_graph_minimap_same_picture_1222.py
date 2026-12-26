"""The minimap draws the map's picture in every layout (the owner, 2026-12-22: "the tree layout in the
graph looks funky in the mini map").

Measured at 2000x1000, each layout picked from the one before, the dots' distance from the map's in
minimap px: tree 14.6 (68 at 1440x900), radial 132, treemap 101, tessellation 184, timeline 183, subway
217, matrix 352, force 0.1. It was painted at the glide's start from `x` and never again, so it showed
the layout before; and a tree's and a radial's lines were straight chords. Runs the real
`graphMinimapPaint` in node on a stand-in page, mid-glide."""

import json
import subprocess

import pytest

from tests._app_js import frontend_text, with_pieces
from tests._js_scope import canvas_text

GRAPH = with_pieces("graph.js")
MINI = frontend_text("graph-minimap.js")


def _fn(name: str) -> str:
    start = GRAPH.index(f"\nfunction {name}(") + 1
    return GRAPH[start : GRAPH.index("\n}\n", start) + 2]


def _paint(tree: str, edges: str = "[{ source: nodes[0], target: nodes[1] }]", curved: bool = True) -> dict:
    code = MINI[MINI.index("function graphMinimapChildren(") : MINI.index("//: **Every camera move glides")]
    consts = "\n".join(ln for ln in GRAPH.splitlines() if ln.startswith("const ARC_FIT = "))
    script = f"""
const GRAPH_MINIMAP_W = 168, GRAPH_MINIMAP_H = 112;
{consts}
const el = () => ({{
  children: [], attrs: {{}}, setAttribute(k, v) {{ this.attrs[k] = v; }}, get lastElementChild() {{ return this.children.at(-1); }},
  insertAdjacentHTML(_, html) {{ for (const m of html.matchAll(/<(\\w+)[^>]*><\\/\\w+>/g)) this.children.push(Object.assign(el(), {{ tag: m[1] }})); }},
}});
const parts = {{}};
const document = {{ getElementById: (id) => (id === "graph-minimap-here" ? null : (parts[id] ??= el())) }};
let graphMinimapQueued = 0, graphMinimapStale = false, graphMinimapProjection = null, graphKeyboardId = null;
const graphMinimapShown = () => {{}}, graphMinimapFrame = () => {{}};
// A glide under way: `x` is where the last layout had each note, `_toX` where this one puts it.
const nodes = [[0, 0], [200, 100], [400, -60]].map(([x, y], i) => ({{ id: i, x: 900 - 300 * i, y: 40 * i, _toX: x, _toY: y, angle: i, radius: 100 * i }}));
const graphNodesRef = nodes;
const GraphCanvasKit = {{ gcCurvedLinks: () => {json.dumps(curved)}, gcBowPoint: (a, b) => ({{ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 + 28 }}) }};
const d3 = {{ linkRadial: () => {{ let a, r; const f = (l) => `R${{a(l.source)}},${{r(l.source)}} ${{a(l.target)}},${{r(l.target)}}`; f.angle = (v) => ((a = v), f); f.radius = (v) => ((r = v), f); return f; }} }};
const tree = {tree};
const gcTab = {{ tree, edges: {edges}, nodes }};
{_fn("hierarchyPath")}
{_fn("arcPath")}
{code}
graphMinimapPaint();
const svg = parts["graph-minimap-svg"];
const spots = parts["graph-minimap-dots"].children.map((d) => svg._toCanvas(+d.attrs.cx, +d.attrs.cy));
const own = nodes.map((n) => ({{ ...n, x: n._toX, y: n._toY }}));
const drawn = tree && !tree.miniPath && !tree.treemap ? (tree.arc ? arcPath : hierarchyPath)({{ source: own[0], target: own[1] }}, tree.radial) : null;
const [ox, oy] = graphMinimapProjection.toMini(0, 0), scale = graphMinimapProjection.toMini(1, 0)[0] - ox;
const group = parts["graph-minimap-edges"];
console.log(JSON.stringify({{ spots, scale, ox, oy, lines: group.children.map((c) => c.attrs.d), transform: group.attrs.transform, drawn }}));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


LAYOUTS = {
    "force": "null",
    "tree": "{ radial: false, arc: false }",
    "radial": "{ radial: true }",
    "arc": "{ arc: true }",
    "treemap": "{ treemap: [], map: false }",
    "own": "{ miniPath: (l, m) => `M${m(l.source.x, l.source.y)}L${m(l.target.x, l.target.y)}` }",
}


@pytest.mark.parametrize("kind", LAYOUTS)
def test_every_dot_is_where_the_map_puts_the_note_mid_glide(kind: str) -> None:
    out = _paint(LAYOUTS[kind])
    for got, want in zip(out["spots"], [[0, 0], [200, 100], [400, -60]], strict=True):
        assert got == pytest.approx(want, abs=0.1 / out["scale"])


@pytest.mark.parametrize("kind", ["tree", "radial", "arc"])
def test_a_trees_lines_are_the_maps_own_paths(kind: str) -> None:
    out = _paint(LAYOUTS[kind])
    assert out["lines"] == [out["drawn"]]
    assert out["transform"].startswith("translate(") and f"scale({out['scale']:.5f})" in out["transform"]


def test_a_force_line_bows_as_the_map_bows_it_and_is_straight_when_the_map_is() -> None:
    assert "Q" in _paint("null")["lines"][0]
    straight = _paint("null", curved=False)["lines"][0]
    assert "Q" not in straight and "L" in straight


def test_a_map_with_no_lines_has_none_in_its_picture() -> None:
    assert "".join(_paint(LAYOUTS["treemap"], edges="[]")["lines"]) == ""


def test_the_picture_is_painted_again_when_an_arc_is_flattened() -> None:
    for name in ("gcBalanceArc", "gcFrameArc"):
        body = canvas_text()[canvas_text().index(f"\nfunction {name}(") + 1 :]
        assert "graphMinimapQueuePaint();" in body[: body.index("\n}\n")], name
