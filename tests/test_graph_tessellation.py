"""GRAPH_PLAN Q31: the Tessellation view (Cells and Hexes) and the Map's two fixes.

The owner's decision: one Tessellation view with two looks, Cells (a link-weighted
Voronoi, the default) and Hexes (hexagons grouped by category); the Map (treemap)
gets tile area by link weight and category names that are never cut. The layout
functions are pure and run here in node with the vendored d3 (as
`test_graph_treemap.py` does); the drawing, the picker, the lazy bundle and the
help are read from source. Real drawing is checked in a browser sweep, not here.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import canvas_text
from tests._app_js import index_html_text, with_pieces, shared_js

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
GRAPH = with_pieces("graph.js")
CANVAS = canvas_text()
TESS = (JS / "graph-tessellate.js").read_text(encoding="utf-8") if (JS / "graph-tessellate.js").exists() else ""
HTML = index_html_text()
D3 = ROOT / "frontend" / "vendor" / "d3.v7.min.js"

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _function(text: str, name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


def _run(body: str) -> dict:
    script = "\n".join(
        [
            f"const d3 = require({json.dumps(str(D3))});",
            "const prefs = { get: () => null };",
            _function(GRAPH, "layoutTreemap"),
            "globalThis.window = {};",
            shared_js(),
            TESS,
            "const { layout: layoutTessellation, fit: fitHeaderLabel } = window.gcTess;",
            """
const W = 1400, H = 800;
const counts = { Work: 220, Home: 130, Travel: 70, Ideas: 45, Money: 25, Reading: 10 };
function build(seed) {
  let s = seed;
  const rnd = () => ((s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296);
  const nodes = [];
  let id = 1;
  for (const [category, n] of Object.entries(counts)) for (let i = 0; i < n; i++) nodes.push({ id: id++, category, preview: `${category} ${i}` });
  const degree = new Map();
  const near = new Map(nodes.map((n) => [n.id, new Set()]));
  for (let i = 0; i < nodes.length * 1.4; i++) {
    const a = nodes[Math.floor(rnd() * nodes.length)];
    const b = rnd() < 0.8 ? nodes.filter((n) => n.category === a.category)[Math.floor(rnd() * counts[a.category])] : nodes[Math.floor(rnd() * nodes.length)];
    if (a === b || near.get(a.id).has(b.id)) continue;
    near.get(a.id).add(b.id); near.get(b.id).add(a.id);
    degree.set(a.id, (degree.get(a.id) || 0) + 1);
    degree.set(b.id, (degree.get(b.id) || 0) + 1);
  }
  return { nodes, info: { degree, near } };
}
const area = (p) => Math.abs(d3.polygonArea(p));
""",
            body,
        ]
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


@needs_node
def test_cells_tile_each_category_with_no_gaps_and_follow_link_weight():
    r = _run(
        """
const { nodes, info } = build(7);
const t0 = Date.now();
const out = layoutTessellation(nodes.map((n) => ({ ...n })), W, H, info, "cells");
const ms = Date.now() - t0;
const cells = out.tess.cells;
const rects = new Map(out.treemap.map((c) => [c.category, c]));
const sums = {};
for (const c of cells) sums[c.category] = (sums[c.category] || 0) + area(c.poly);
const gaps = out.treemap.map((c) => {
  const box = (c.x1 - c.x0 - 10) * (c.y1 - c.y0 - c.head - 5);
  return Math.abs(sums[c.category] - box) / box;
});
const inside = cells.every((c) => {
  const r = rects.get(c.category);
  return c.poly.every(([x, y]) => x >= r.x0 - 0.01 && x <= r.x1 + 0.01 && y >= r.y0 - 0.01 && y <= r.y1 + 0.01);
});
const xs = cells.map((c) => 1 + (info.degree.get(c.id) || 0));
const ys = cells.map((c) => area(c.poly));
const mean = (a) => a.reduce((p, q) => p + q, 0) / a.length;
const mx = mean(xs), my = mean(ys);
let sxy = 0, sxx = 0, syy = 0;
for (let i = 0; i < xs.length; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) ** 2; syy += (ys[i] - my) ** 2; }
console.log(JSON.stringify({
  ms, notes: out.nodes.length, cells: cells.length, maxGap: Math.max(...gaps), inside,
  corr: sxy / Math.sqrt(sxx * syy),
  finite: out.nodes.every((n) => Number.isFinite(n.x) && Number.isFinite(n.y) && n.fx === n.x && n.cell.w > 0 && n.cell.h > 0),
  look: out.tess.look, links: out.links.length,
}));
"""
    )
    assert r["notes"] == r["cells"] == 500
    assert r["finite"] and r["inside"] and r["links"] == 0 and r["look"] == "cells"
    assert r["maxGap"] < 0.01, r
    assert r["corr"] > 0.5, r  # a well-linked note owns a bigger cell
    assert r["ms"] < 400, r


@needs_node
def test_cells_survive_one_two_and_three_notes():
    r = _run(
        """
const res = [1, 2, 3].map((n) => {
  const nodes = Array.from({ length: n }, (_, i) => ({ id: i + 1, category: "Solo", preview: "x" }));
  const out = layoutTessellation(nodes, 600, 400, { degree: new Map(), near: new Map() }, "cells");
  return out.tess.cells.length === n && out.nodes.every((p) => Number.isFinite(p.x) && Number.isFinite(p.y));
});
console.log(JSON.stringify({ res, empty: layoutTessellation([], 600, 400, null, "cells").nodes.length }));
"""
    )
    assert r["res"] == [True, True, True] and r["empty"] == 0


@needs_node
def test_hexes_are_regular_grouped_by_category_and_linked_notes_sit_close():
    r = _run(
        """
const { nodes, info } = build(11);
const out = layoutTessellation(nodes.map((n) => ({ ...n })), W, H, info, "hexes");
const cells = out.tess.cells;
const rects = new Map(out.treemap.map((c) => [c.category, c]));
const side = (p) => Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]);
const regular = cells.every((c) => c.poly.length === 6 && Math.abs(side(c.poly) - side(c.poly.slice(2))) < 1e-6);
const inside = cells.every((c) => { const r = rects.get(c.category); return c.poly.every(([x, y]) => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1); });
const sizes = new Set(cells.map((c) => Math.round(area(c.poly))));
const byId = new Map(out.nodes.map((n) => [n.id, n]));
let linked = 0, nl = 0, any = 0, na = 0;
for (const [a, set] of info.near) for (const b of set) {
  const p = byId.get(a), q = byId.get(b);
  if (p.category !== q.category) continue;
  linked += Math.hypot(p.x - q.x, p.y - q.y); nl++;
}
const inCat = out.nodes.filter((n) => n.category === "Work");
for (let i = 0; i < inCat.length; i++) for (let j = i + 1; j < inCat.length; j++) { any += Math.hypot(inCat[i].x - inCat[j].x, inCat[i].y - inCat[j].y); na++; }
const distinct = new Set(out.nodes.map((n) => `${Math.round(n.x)},${Math.round(n.y)}`)).size;
console.log(JSON.stringify({ n: cells.length, regular, inside, sizes: sizes.size, ratio: (linked / nl) / (any / na), distinct, look: out.tess.look }));
"""
    )
    assert r["n"] == 500 and r["regular"] and r["inside"] and r["look"] == "hexes"
    assert r["sizes"] == 1, r  # one hexagon size under every category
    assert r["distinct"] == 500
    assert r["ratio"] < 0.85, r  # linked notes are nearer than two notes of a category


@needs_node
def test_map_tile_area_follows_link_weight_and_defaults_to_the_count():
    r = _run(
        """
const { nodes, info } = build(3);
const flat = layoutTreemap(nodes.map((n) => ({ ...n })), W, H);
const weighted = layoutTreemap(nodes.map((n) => ({ ...n })), W, H, info);
const w = (id) => 1 + Math.min(info.degree.get(id) || 0, 12);
const want = {}; let total = 0;
for (const n of nodes) { want[n.category] = (want[n.category] || 0) + w(n.id); total += w(n.id); }
// The smallest categories keep a fortieth of the page, so their names still fit (e2afc6308); the rest share what is left by weight.
const least = 0.025 * total;
total = 0;
for (const c in want) total += want[c] = Math.max(want[c], least);
const err = weighted.treemap.map((c) => {
  const share = want[c.category] / total;
  const inner = (c.x1 - c.x0) * (c.y1 - c.y0);
  return { cat: c.category, count: c.count, share, got: inner / (W * H) };
});
console.log(JSON.stringify({ flat: flat.treemap.map((c) => c.count), counts, err }));
"""
    )
    assert sorted(r["flat"], reverse=True) == [220, 130, 70, 45, 25, 10]
    # No category is given less than 2.5% of the page (a box of two notes was a sliver with no name); the rest share what is left.
    floored = {row["cat"]: max(row["share"], 0.025) for row in r["err"]}
    for row in r["err"]:
        row["share"] = floored[row["cat"]] / sum(floored.values())
        assert row["count"] == r["counts"][row["cat"]]  # the header still counts notes
        assert abs(row["got"] - row["share"]) < 0.04 * max(row["share"], 0.05) + 0.01, row


@needs_node
def test_a_category_name_is_never_split_inside_a_word():
    """INBOX 1744 ("Literatur / e", "Eve / nts"): wrap at spaces only, two lines
    at most; the last resort is whole words and an ellipsis (Q31 said never an
    ellipsis; the owner's later words moved the means, the intent, no cut
    glyph, stands)."""
    r = _run(
        """
const measure = (t, size) => t.length * size * 0.56;
const names = ["Thoughts", "Literature", "Events", "Communication & Connection", "Thoughts and ideas worth keeping", "Extraordinarily-long-unbroken-category-name", "A"];
const rows = [];
for (const name of names) for (const w of [20, 40, 55, 70, 110, 220, 600]) for (const h of [14, 21, 30, 36, 60]) {
  const fit = fitHeaderLabel(measure, name, 7, w, h);
  if (!fit) { rows.push({ name, w, h, dropped: true }); continue; }
  const shown = fit.lines.join(" ").replace(/ \\(7\\)$/, "");
  const tail = shown.replace(/\\u2026$/, "");
  const widest = Math.max(...fit.lines.map((l) => measure(l, fit.size)));
  rows.push({
    name, w, h, size: fit.size, lines: fit.lines.length,
    whole: shown === name || (shown.endsWith("\\u2026") && name.startsWith(tail) && name[tail.length] === " "),
    wide: widest <= w + 1e-6,
    tall: fit.lines.length * (fit.size + 3) <= h + 1e-6,
  });
}
const f = (n, c, w, h) => { const x = fitHeaderLabel(measure, n, c, w, h); return x && x.lines; };
console.log(JSON.stringify({
  rows,
  roomy: f("Thoughts", 2, 400, 20),
  noCount: f("Literature", 4, 70, 15),
  wraps: f("Communication & Connection", 3, 120, 30),
  shrunkSize: fitHeaderLabel(measure, "Literature", 4, 62, 15).size,
  ellipsis: f("Thoughts and ideas worth keeping", 2, 90, 30),
  narrowWord: f("Literature", 4, 30, 30),
  amp: f("Academics & Tech Notes", 4, 76, 15),
}));
"""
    )
    shown = [row for row in r["rows"] if not row.get("dropped")]
    assert len(shown) > 60
    for row in shown:
        assert row["whole"] and row["wide"] and row["tall"] and row["lines"] <= 2, row
    assert r["roomy"] == ["Thoughts (2)"]  # room: name and count on one line
    assert r["noCount"] == ["Literature"]  # no room for the count: dropped
    assert r["wraps"] == ["Communication &", "Connection"]
    assert r["shrunkSize"] < 12  # one step down before an ellipsis
    assert r["ellipsis"][-1].endswith("…") and r["ellipsis"][0].startswith("Thoughts")
    assert r["amp"] is None or not r["amp"][-1].endswith("&\u2026")  # never ends on a bare ampersand
    assert r["narrowWord"] is None  # a word wider than the room: left out, never split


def test_the_view_is_a_lazy_layout_beside_the_others():
    assert TESS, "frontend/js/graph-tessellate.js is the lazy module"
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert "/js/graph-tessellate.js" in entries[entries.index("graph: [") : entries.index("graph: [") + 600]
    assert "graph-tessellate.js" not in HTML  # not a boot script
    options = HTML[HTML.index('<select id="graph-layout"') :]
    options = options[: options.index("</select>")]
    layouts = re.findall(r'value="(\w+)"', options)
    assert layouts[layouts.index("treemap") + 1] == "tessellation"
    assert '"tessellation"' in GRAPH[GRAPH.index("function graphLayout()") :][:300]
    assert 'if (kind === "tessellation") return gcTess.layout(' in GRAPH
    look = HTML[HTML.index('<select id="graph-tess-look"') :]
    look = look[: look.index("</select>")]
    assert re.findall(r'value="(\w+)"', look) == ["cells", "hexes"]
    assert re.search(r'id="graph-tess-row"[^>]*\bhidden\b|\bhidden\b[^>]*id="graph-tess-row"', HTML)
    assert '"graph-tess-look"' in GRAPH[GRAPH.index("const GRAPH_DEFAULTS") :][:900]


def test_the_drawing_and_hit_test_are_wired():
    # L-graph-131: the tiles are the notes, painted where every other layout paints its dots.
    assert "if (tess) gcInkFloor(s), gcTess.paint(f, haloByColour);" in CANVAS
    assert "else gcPaintNodes(f, haloByColour, hotHalos);" in CANVAS
    assert "gcTess.nodeAt(" in _function(CANVAS, "gcNodeAtWorld")
    assert "gcTess.titleAt(" in CANVAS
    assert "gcTess.fit(" in _function(CANVAS, "gcDrawTreemap")
    assert "gcEllipsize(" not in _function(CANVAS, "gcDrawTreemap")
    # The width and height are one pair since the tree gets its fit's room too (2026-12-22, `gcLayoutRoom`).
    # L-world-class-175 added the sliders as a sixth argument; the info still rides fifth.
    assert "layoutHierarchy(visibleNodes.map((n) => ({ ...n })), s.layoutKind, ...room, gcTess.info(visibleEdges, visibleNodes, graphSizeMode.share(s.layoutKind)), gcWorkerParams(s))" in CANVAS


def test_the_module_adds_one_name_to_the_shared_scope():
    """Wrapped whole (ranked row 37a): the global-names ratchet may not rise."""
    assert TESS.lstrip().split("\n")[-1] == "})();" or TESS.rstrip().endswith("})();")
    assert "Object.assign(window, {\n    gcTess: {" in TESS


def test_the_help_names_the_view():
    from tests._help_text import help_core_text

    text = help_core_text()
    assert "Tessellation" in text and "Cells" in text and "Hexes" in text
    #: The View's one help button is the Layout row's since L-ui-modernisation-2904, and these are its words.
    view_help = HTML[HTML.index('id="graph-layout-help"') :][:2500]
    assert "Tessellation" in view_help and "Cells" in view_help and "Hexes" in view_help


def test_a_cell_pans_and_no_note_is_a_node_for_a_gesture():
    """The owner, 2026-11-11: "it's hard to drag pan on the tessellation view".
    Cells tile the whole view, so a cell that refused the pan left only the
    borders to drag by. The pan filter and the lasso ask with `dotOnly`; a
    hover and a click still take the whole cell. Since L-graph-131 no dot is
    drawn in this view (the cell is the note), so a gesture finds no note at
    all there: an invisible dot may not refuse a pan."""
    body = _function(CANVAS, "gcNodeAtWorld")
    assert "dotOnly = false" in body
    assert "if (s.tree && s.tree.tess) return dotOnly ? null : gcTess.nodeAt(x, y, s);" in body
    assert body.index("s.tree.tess") < body.index("gcTreeIndex(s)"), "the cell answers before any dot is looked for"
    assert "!gcNodeAtWorld(x, y, s, true) && !(s.layoutKind" in CANVAS
    assert "if (gcNodeAtWorld(x, y, s, true)) return;" in CANVAS
    # A wobble under the drag threshold is still a click on the cell.
    assert ".clickDistance(GC_DRAG_THRESHOLD_PX)" in CANVAS


@needs_node
def test_a_category_header_band_is_the_target_not_the_cells_below_it():
    """INBOX 1744: the band is the rectangle's top `head` px; a point under it
    (a cell) and a point off every rectangle are no category."""
    script = "\n".join(
        [
            "globalThis.gcTab = null; globalThis.gcVisibleAtTime = () => true; globalThis.gcBubbleAt = () => null; globalThis.gcGroupAt = () => null;",
            CANVAS[CANVAS.index("const gcCat = (() => {") : CANVAS.index("\n})();\n", CANVAS.index("const gcCat = (() => {")) + 7],
            """
const s = { size: "full", tree: { treemap: [
  { category: "Events", x0: 0, y0: 0, x1: 100, y1: 80, head: 32 },
  { category: "Work", x0: 100, y0: 0, x1: 200, y1: 80, head: 18 },
] } };
const pane = { size: "pane", tree: s.tree };
console.log(JSON.stringify({
  inBand: gcCat.at(50, 20, s).category,
  second: gcCat.at(150, 10, s).category,
  below: gcCat.at(50, 60, s),
  off: gcCat.at(500, 5, s),
  pane: gcCat.at(50, 20, pane),
  group: gcCat.of({ isGroup: true, id: "group:Home", category: "Home" }, 0, 0, s),
  root: gcCat.of({ isGroup: true, id: "root" }, 0, 0, s),
  note: gcCat.of({ id: 3, category: "Home" }, 50, 20, s),
  bare: gcCat.of(null, 50, 20, s),
  none: gcCat.of(null, 50, 60, s),
}));
""",
        ]
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert (r["inBand"], r["second"]) == ("Events", "Work")
    assert r["below"] is None and r["off"] is None and r["pane"] is None
    assert (r["group"], r["bare"]) == ("Home", "Events")
    assert r.get("root") is None and r.get("note") is None and r.get("none") is None  # undefined drops from JSON


def test_the_category_target_is_wired_to_click_double_click_menu_hold_and_keys():
    assert "gcCat.select(band.category, s, event.shiftKey)" in CANVAS
    assert "gcCat.frame(band, s)" in CANVAS
    assert CANVAS.count("gcCat.menu(category,") == 2  # right-click and the hold
    assert "categoryMenuItems(meta)" in CANVAS[CANVAS.index("const gcCat = ") :][:3000]  # the app's own rows
    assert "gcCat.select(node.category" in _function(CANVAS, "gcClickNode")  # Tree and Radial
    assert "s.kbCat" in _function(CANVAS, "gcDrawTreemap")
    assert 'event.key === "c"' in GRAPH and "gcCat.select(category, gcTab" in GRAPH
    css = (ROOT / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")
    assert "#graph-canvas.graph-cat-hover" in css


def test_the_guide_has_a_graph_categories_topic():
    from tessellate.ai.help_chat import HELP_TOPICS

    body = next(t["body"] for t in HELP_TOPICS if t["id"] == "graph-categories")
    assert len(body) < 1900 and "Shift" in body and "Esc" in body


@needs_node
def test_cells_are_pulled_in_to_tiles_and_regions_keep_a_gap():
    """INBOX 1744 (mock A): `inset` pulls a convex cell in by d on every side;
    the cells keep `TESS_PAD` off their rectangle, so regions are apart."""
    r = _run(
        """
const sq = [[0, 0], [10, 0], [10, 10], [0, 10]];
const cw = [[0, 0], [0, 10], [10, 10], [10, 0]];
const small = window.gcTess.inset([[0, 0], [2, 0], [2, 2], [0, 2]], 1.5);
const L = layoutTessellation(build(5).nodes, 1400, 800, build(5).info, "cells");
const cats = new Map();
for (const c of L.tess.cells) {
  if (!cats.has(c.category)) cats.set(c.category, [1e9, 1e9, -1e9, -1e9]);
  const b = cats.get(c.category);
  for (const [x, y] of c.poly) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); }
}
let slack = 1e9;
for (const q of L.treemap) { const b = cats.get(q.category); slack = Math.min(slack, b[0] - q.x0, q.x1 - b[2], q.y1 - b[3]); }
console.log(JSON.stringify({
  area: d3.polygonArea(window.gcTess.inset(sq, 1)), areaCw: d3.polygonArea(window.gcTess.inset(cw, 1)),
  gone: small.length, slack,
}));
"""
    )
    assert abs(abs(r["area"]) - 64) < 1e-6 and abs(abs(r["areaCw"]) - 64) < 1e-6  # 10x10 pulled in 1 each side
    assert r["gone"] == 0  # a cell thinner than the gap vanishes rather than inverts
    assert r["slack"] >= 5 - 1e-6  # every region's cells keep clear of its rectangle



def test_a_saved_view_keeps_the_tessellation_look():
    """INBOX 1744 (q31-1110): the view captures the Look and puts it back before
    the layout's change event re-lays the cells out."""
    assert "graphCaptureSettings()" in _function(GRAPH, "graphCaptureView")  # "graph-tess-look" is a table row
    apply = _function(GRAPH, "graphApplySettings")
    assert apply.index('"graph-tess-look"') < apply.index("layout.dispatchEvent")


def test_a_new_note_glides_into_its_cell_from_its_category_header():
    """INBOX 1744 (q31-1110): in the Map and Tessellation a note new to a map
    that was already there starts at its category's header and glides to its
    cell (a few at a time; reduced motion cuts, as the tween's first line)."""
    body = _function(CANVAS, "gcTweenFromPrior")
    assert body.index("if (gcStill()) return;") < body.index("s.tree.treemap")
    assert "prior.size && s.tree && s.tree.treemap" in body
    assert "node._fromY = home.y0 + (home.head || 18) / 2;" in body
    assert "fresh <= 12" in body


PAINT_STUB = """
globalThis.Path2D = class { moveTo() {} lineTo() {} arcTo() {} closePath() {} };
globalThis.gcTokens = { ink: "#1b1f2a", card: "#ffffff", ground: [247, 245, 243], font: "sans-serif" };
globalThis.performance = globalThis.performance || { now: () => 0 };
globalThis.gcStill = () => true;
const { nodes, info } = build(3);
const L = layoutTessellation(nodes, 1400, 800, info, "cells");
const byId = new Map(nodes.map((n) => [n.id, n]));
const cellOf = new Map(L.tess.cells.map((c) => [c.id, c]));
const calls = [];
let alpha = 1, width = 1, fillStyle = "";
const ctx = {
  save() {}, restore() {}, translate() {}, rotate() {},
  set globalAlpha(v) { alpha = v; }, get globalAlpha() { return alpha; },
  set fillStyle(v) { fillStyle = v; }, set strokeStyle(v) {}, set lineWidth(v) { width = v; }, set lineJoin(v) {},
  set textAlign(v) {}, set textBaseline(v) {}, set font(v) {},
  measureText: (t) => ({ width: t.length * 6 }),
  fill(path) { calls.push({ op: "fill", path, alpha, fillStyle }); },
  stroke(path) { calls.push({ op: "stroke", path, alpha, width }); },
  fillText(text, x, y) { calls.push({ op: "text", text, x, y }); },
  arc() { calls.push({ op: "arc" }); }, drawImage() { calls.push({ op: "image" }); }, beginPath() {},
};
const frame = (hoveredId, k = 1, extra = {}) => {
  calls.length = 0;
  for (const n of L.nodes) { n._lit = 1; n._dim = false; n._marked = false; }
  const halo = new Map([["#4e79a7", { colour: "#4e79a7", nodes: L.nodes }]]);
  const s = { tree: L, selected: new Set(), hoveredId, byId };
  window.gcTess.paint({ s, ctx, k, over: false, litAlpha: (v) => 0.15 + 0.85 * v, labelsOn: true, ...extra }, halo);
  return s;
};
"""


@needs_node
def test_a_hovered_cell_is_edged_and_so_are_the_cells_it_links_to():
    """INBOX 1744 (q31-1110, mock A): the Tessellation draws no lines, so a
    hover shows a note's links on the cells themselves. L-graph-131 (the owner,
    2026-12-20: the dot in each cell "looks weird") moved the mark from a fill
    alpha (0.38, 0.27, 0.14 over a dot) to the tile's edge: the hovered tile a
    2.2 px ink stroke, each linked tile a 1.2 px one, no other tile a stroke.
    The frame's own dimming (`gcCollectNodes`) does the rest."""
    r = _run(
        PAINT_STUB
        + """
const hub = [...info.near].find(([, set]) => set.size >= 2)[0];
const near = [...info.near.get(hub)];
frame(hub);
const strokes = calls.filter((c) => c.op === "stroke");
const of = (id) => strokes.filter((c) => c.path === cellOf.get(id)._path).map((c) => c.width);
frame(null);
console.log(JSON.stringify({
  hub: of(hub), near: near.map((id) => of(id)), strokes: strokes.length, nearCount: near.length,
  cold: calls.filter((c) => c.op === "stroke").length,
}));
"""
    )
    assert r["hub"] == [2.2] and all(w == [1.2] for w in r["near"])
    assert r["strokes"] == 1 + r["nearCount"] and r["cold"] == 0


@needs_node
def test_the_cell_is_the_note_no_dot_and_every_tile_filled_with_its_shade():
    """L-graph-131: one opaque fill per note, deeper for more links, and not
    one arc or sprite (the dot every other layout draws)."""
    r = _run(
        PAINT_STUB
        + """
frame(null);
const fills = calls.filter((c) => c.op === "fill");
const shadeOf = (id) => fills.find((c) => c.path === cellOf.get(id)._path).fillStyle;
const byLinks = [...L.nodes].sort((a, b) => (info.near.get(a.id).size) - (info.near.get(b.id).size));
const lum = (rgb) => rgb.match(/\\d+/g).map(Number).reduce((a, b) => a + b, 0);
console.log(JSON.stringify({
  fills: fills.length, notes: L.nodes.length, dots: calls.filter((c) => c.op === "arc" || c.op === "image").length,
  opaque: fills.every((c) => c.alpha === 1 && /^rgb\\(/.test(c.fillStyle)),
  least: lum(shadeOf(byLinks[0].id)), most: lum(shadeOf(byLinks[byLinks.length - 1].id)),
  leastLinks: info.near.get(byLinks[0].id).size, mostLinks: info.near.get(byLinks[byLinks.length - 1].id).size,
}));
"""
    )
    assert r["fills"] == r["notes"] and r["dots"] == 0 and r["opaque"]
    assert r["mostLinks"] > r["leastLinks"] and r["most"] < r["least"], "more links, a deeper tile (light ground)"


@needs_node
def test_a_title_sits_inside_its_own_cell_whole_words_only():
    """L-graph-131 and the L-graph-99 class: a name drawn for a cell stays
    inside that cell's polygon at every zoom (no name over a neighbour or a
    neighbouring category), is cut only between words, and a cell too small
    for six characters carries none."""
    r = _run(
        PAINT_STUB
        + """
const widthOf = (t) => t.length * 6;
let outside = 0, titled = 0, whole = 0, midWord = 0, tiny = 0;
for (const k of [0.6, 1, 2.5, 6]) {
  for (const cell of L.tess.cells) {
    const text = "Quarterly planning notes for the design review";
    const tile = window.gcTess.inset(cell.poly, 1.5);
    const fit = tile.length ? window.gcTess.title(tile, k, text, widthOf) : null;
    if (!fit) continue;
    titled++;
    if (fit.whole) whole++;
    const words = new Set(text.split(" "));
    for (const [n, line] of fit.lines.entries()) {
      for (const dx of [-line.w / 2, line.w / 2]) for (const dy of [-6.5 / k, 6.5 / k]) {
        if (!d3.polygonContains(cell.poly, [line.x + dx, line.y + dy])) outside++;
      }
      const last = n === fit.lines.length - 1;
      for (const word of line.text.replace(/\\u2026$/, "").split(" ")) if (!words.has(word)) midWord++;
      if (!fit.whole && last && !line.text.endsWith("\\u2026")) midWord++;
    }
    if (fit.lines.map((l) => l.text).join(" ").replace("\\u2026", "").length < 6) tiny++;
  }
}
const small = window.gcTess.title([[0, 0], [20, 0], [20, 12], [0, 12]], 1, "Budget", widthOf);
const big = window.gcTess.title([[0, 0], [300, 0], [300, 80], [0, 80]], 1, "Budget for the Japan trip", widthOf);
// The server clips a name at forty characters, mid-word ("... plan wo..."): the half word goes, the mark stays.
const cut = window.gcTess.title([[0, 0], [400, 0], [400, 80], [0, 80]], 1, "Research note 84: sketch system plan wo...", widthOf);
// 32 characters at 6 px in a 200 px tile: the name fits one line, the mark does not, so the last word wraps with it.
const wrap = window.gcTess.title([[0, 0], [200, 0], [200, 80], [0, 80]], 1, "Research note 294: gate notebook wor...", widthOf);
console.log(JSON.stringify({ outside, titled, whole, midWord, tiny, small, bigLines: big.lines.length, bigWhole: big.whole, cut: cut.lines.map((l) => l.text), wrap: wrap.lines.map((l) => l.text) }));
"""
    )
    assert r["cut"] == ["Research note 84: sketch system plan\u2026"]
    assert r["wrap"] == ["Research note 294: gate", "notebook\u2026"]
    assert r["titled"] > 100 and r["whole"] > 0
    assert r["outside"] == 0 and r["midWord"] == 0 and r["tiny"] == 0
    assert r["small"] is None and r["bigLines"] == 1 and r["bigWhole"] is True


@needs_node
def test_a_title_is_drawn_in_the_tile_and_text_holds_contrast_on_every_shade():
    """The painter writes the fitted lines, and ink on the tile's fill holds
    4.5:1 (WCAG 1.4.3) for the whole automatic palette on a light and a dark
    ground, at none and at many links."""
    r = _run(
        PAINT_STUB
        + """
frame(null, 4);
const texts = calls.filter((c) => c.op === "text").length;
const palette = ["#4e79a7", "#f28e2c", "#e15759", "#76b7b2", "#59a14f", "#edc949", "#af7aa1", "#ff9da7", "#9c755f", "#bab0ab", "#1b1f2a", "#ffffff"];
let worst = 99;
for (const [ground, ink] of [["rgb(247,245,243)", "#1b1f2a"], ["#14161c", "#e8eaf0"]]) {
  for (const colour of palette) for (const links of [0, 3, 8, 20]) {
    const shade = window.gcTess.shade(colour, ground, ink, links).match(/\\d+/g).map(Number);
    const inkRgb = ink.match(/[0-9a-f]{2}/gi).map((h) => parseInt(h, 16));
    worst = Math.min(worst, window.gcTess.contrast(shade, inkRgb));
  }
}
console.log(JSON.stringify({ texts, worst }));
"""
    )
    assert r["texts"] > 50 and r["worst"] >= 4.5, r


def test_rings_and_the_selection_are_strokes_on_the_tile_and_names_float_only_when_they_must():
    """L-graph-131: the keyboard's ring, a match, an open note and a selected
    note are stroked on the tile's edge, a cell is in view while its box is,
    and the floating names are left to the pointed-at or matched notes whose
    title their tile could not hold whole."""
    rings = _function(CANVAS, "gcDrawRings")
    assert "const tile = gcTess.outline(s, node);" in rings and "ctx.stroke(...(tile ? [tile] : []));" in rings
    assert "const tile = gcTess.outline(s, node);" in _function(CANVAS, "gcDrawSelection")
    draw = _function(CANVAS, "gcDraw")
    assert "? (n) => gcTess.inView(n, view)" in draw
    assert "if (!tess) gcAddLandmarkLabels(f, wanted, drawn);" in draw
    assert "const labelled = tess ? gcTess.loose(f, wanted) : wanted;" in draw
    assert "!node._tessTitled && (node.id === s.hoveredId || node._marked || (hl.active && hl.searchOk(node)))" in TESS
    assert "gcTess.paint(" not in _function(CANVAS, "gcDrawUnder"), "nothing of a note is drawn under the lines any more"


def test_tessellate_is_defined_before_the_canvas_can_draw() -> None:
    """`gcTess` exists before graph-canvas.js runs.

    The lazy bundle's files execute one by one with frames between them; with
    graph-tessellate.js last, a draw graph-canvas.js had scheduled ran first
    and threw "gcTess is not defined" in gcDraw (undo.js, 30 page errors).
    """
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")  # the bundle table left app.js
    bundle = entries[entries.index("graph: [") : entries.index("]", entries.index("graph: ["))]
    assert bundle.index("/js/graph-tessellate.js") < bundle.index("/js/graph-canvas.js")
