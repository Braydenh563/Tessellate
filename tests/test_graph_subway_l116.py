"""Source text: the drawing and the picker cannot be asserted here, only read (the browser sweep measures them).

L-graph-116: the Subway layout, categories as coloured lines, notes as stations on a grid, links
routed as horizontal, vertical or 45 degree runs with rounded corners.

The maths is pure (`gcLayouts.subway.layout` and `.route`, graph-subway.js) and runs here in node;
the picker, the help line, the lazy bundle and the Guide are read from source.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _run(body: str):
    script = "\n".join(
        [
            "globalThis.window = globalThis; window.gcLayouts = {};",
            (JS / "graph-subway.js").read_text(encoding="utf-8"),
            """
function build(n, cats) {
  const nodes = [];
  for (let i = 0; i < n; i++) nodes.push({ id: i + 1, category: 'C' + (i % cats), preview: 'Note ' + i });
  const degree = new Map(), near = new Map(), links = [];
  const touch = (a, b) => { degree.set(a, (degree.get(a) || 0) + 1); if (!near.has(a)) near.set(a, new Set()); near.get(a).add(b); };
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j += 1) if ((i * 7 + j * 3) % 11 === 0 && j - i < 40) { links.push([i + 1, j + 1]); touch(i + 1, j + 1); touch(j + 1, i + 1); }
  return { nodes, info: { degree, near }, links };
}
const S = window.gcLayouts.subway;
""",
            body,
        ]
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_node
def test_stations_sit_one_per_grid_cell_in_lines_at_40_500_and_2000_notes():
    got = _run(
        """
const res = [];
for (const [n, cats] of [[40, 4], [500, 10], [2000, 12]]) {
  const { nodes, info } = build(n, cats);
  const t0 = Date.now();
  const tree = S.layout(nodes.map((x) => ({ ...x })), 1000, 700, info);
  const ms = Date.now() - t0;
  const g = tree.subway.grid;
  const cells = new Set(tree.nodes.map((p) => Math.round(p.x / g - 0.5) + ',' + Math.round(p.y / g - 0.5)));
  const off = tree.nodes.filter((p) => Math.abs((p.x / g - 0.5) % 1) > 1e-9 || Math.abs((p.y / g - 0.5) % 1) > 1e-9).length;
  const inLines = tree.subway.lines.reduce((s, l) => s + l.order.length, 0);
  res.push({ n, got: tree.nodes.length, cells: cells.size, off, lines: tree.subway.lines.length, inLines, ms, last: tree.subway.lines[tree.subway.lines.length - 1].name });
}
console.log(JSON.stringify(res));
"""
    )
    for r in got:
        assert r["got"] == r["n"] == r["cells"] == r["inLines"]
        assert r["off"] == 0
    assert [r["lines"] for r in got] == [4, 9, 9]
    assert got[2]["last"] == "Other categories"
    assert got[2]["ms"] < 100


@needs_node
def test_routes_are_horizontal_vertical_or_45_degrees_and_end_on_their_stations():
    got = _run(
        """
const { nodes, info, links } = build(300, 6);
const tree = S.layout(nodes.map((x) => ({ ...x })), 1000, 700, info);
const byId = new Map(tree.nodes.map((n) => [n.id, n]));
let bad = 0, ends = 0, diag = 0, straight = 0;
for (const [a, b] of links) {
  const A = byId.get(a), B = byId.get(b);
  const pts = S.route(A, B);
  if (pts[0][0] === A.x && pts[0][1] === A.y && pts[pts.length - 1][0] === B.x && pts[pts.length - 1][1] === B.y) ends++;
  for (let i = 1; i < pts.length; i++) {
    const dx = Math.abs(pts[i][0] - pts[i - 1][0]), dy = Math.abs(pts[i][1] - pts[i - 1][1]);
    if (dx < 1e-9 && dy < 1e-9) continue;
    if (dx < 1e-9 || dy < 1e-9) straight++;
    else if (Math.abs(dx - dy) < 1e-6) diag++;
    else bad++;
  }
}
const edge = { source: byId.get(links[0][0]), target: byId.get(links[0][1]) };
console.log(JSON.stringify({ total: links.length, bad, ends, diag, straight, path: tree.path(edge), curved: /Q/.test(tree.path(edge)) || /^M[^QC]*$/.test(tree.path(edge)) }));
"""
    )
    assert got["bad"] == 0 and got["ends"] == got["total"] > 0
    assert got["diag"] > 0 and got["straight"] > 0
    assert got["path"].startswith("M")


@needs_node
def test_interchanges_are_ringed_the_map_is_deterministic_and_hooks_answer():
    got = _run(
        """
const { nodes, info, links } = build(400, 8);
const one = S.layout(nodes.map((x) => ({ ...x })), 1000, 700, info);
const two = S.layout(nodes.slice().reverse().map((x) => ({ ...x })), 1000, 700, info);
const key = (t) => JSON.stringify(t.nodes.map((n) => [n.id, n.x, n.y]).sort((p, q) => p[0] - q[0]));
const byId = new Map(one.nodes.map((n) => [n.id, n]));
const [a, b] = links[0].map((id) => byId.get(id));
const edge = { source: a, target: b, kind: 'link' };
const pts = S.route(a, b), mid = pts[Math.floor(pts.length / 2)];
console.log(JSON.stringify({ same: key(one) === key(two), rings: one.subway.interchanges.length, ringsMax: Math.max(3, Math.ceil(400 / 10)), near: one.dist(edge, mid[0], mid[1]), far: one.dist(edge, a.x + 900, a.y + 900), box: one.box(edge).length, frame: one.frame.length, use: one.useLinks, title: one.edgeTitle(edge), mini: one.miniPath(edge, (x, y) => [x, y]).startsWith('M') }));
"""
    )
    assert got["same"]
    assert 1 <= got["rings"] <= got["ringsMax"]
    assert got["near"] < 1 and got["far"] > 100
    assert got["box"] == 4 and got["frame"] == 2 and got["use"] and got["mini"]
    assert "Click to see this connection" in got["title"]


def test_the_picker_the_help_the_bundle_and_the_guide_know_the_subway():
    html = index_html_text()
    assert '<option value="subway">Subway</option>' in html
    help_block = html[html.index('id="graph-layout-help"') :]
    assert "Subway draws each category" in help_block[: help_block.index("</div>")]
    assert "/js/graph-subway.js" in (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert '"subway"' in (JS / "graph-layout.js").read_text(encoding="utf-8")
    guide = (ROOT / "src" / "tessellate" / "ai" / "help_topics_core_tail.py").read_text(encoding="utf-8")
    assert "Subway" in guide
