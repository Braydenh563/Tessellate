"""Source text: the drawing and the picker cannot be asserted here, only read (the browser sweep measures them).

L-graph-115: the Timeline layout, notes left to right by created_at, links as arcs above the line.

The maths is pure (`gcLayouts.timeline.layout`, graph-timeline.js) and runs here in node; the picker,
the help line, the lazy bundle and the Guide are read from source.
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
            (JS / "graph-timeline.js").read_text(encoding="utf-8"),
            """
const DAY = 86400000, T0 = Date.UTC(2024, 0, 1);
function build(n, spreadDays) {
  const nodes = [];
  for (let i = 0; i < n; i++) nodes.push({ id: i + 1, category: 'C' + (i % 3), preview: 'Note ' + i,
    created_at: new Date(T0 + Math.floor((i * 7919 % n) * spreadDays / n) * DAY).toISOString() });
  return nodes;
}
const T = window.gcLayouts.timeline;
""",
            body,
        ]
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_node
def test_notes_run_left_to_right_by_created_at_and_never_overlap():
    got = _run(
        """
const res = [];
for (const [n, days] of [[40, 400], [500, 900], [2000, 40]]) {
  const nodes = build(n, days);
  // The best of three: what the layout costs, not what else the machine was doing (104 ms once on a busy CI runner).
  let tree, ms = Infinity;
  for (let go = 0; go < 3; go += 1) {
    const t0 = Date.now();
    tree = T.layout(nodes.map((x) => ({ ...x })), 1000, 700, null);
    ms = Math.min(ms, Date.now() - t0);
  }
  const pts = tree.nodes.slice().sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at) || a.id - b.id);
  let back = 0;
  for (let i = 1; i < pts.length; i++) if (pts[i].x < pts[i - 1].x - 0.001) back++;
  let close = 0;
  for (const p of tree.nodes) for (const q of tree.nodes) if (q !== p && Math.abs(q.x - p.x) < 12 && Math.abs(q.y - p.y) < 12) { close++; break; }
  res.push({ n, got: tree.nodes.length, back, close, ms, lanes: tree.timeline.lanes });
}
console.log(JSON.stringify(res));
"""
    )
    for r in got:
        assert r["got"] == r["n"]
        assert r["close"] == 0, r
        assert r["lanes"] <= 16
    assert got[0]["back"] == 0 and got[1]["back"] == 0
    assert got[2]["ms"] < 100


@needs_node
def test_same_day_notes_stack_and_undated_ones_go_to_the_newest_end():
    got = _run(
        """
const same = [1, 2, 3, 4, 5].map((id) => ({ id, category: 'A', preview: 'n' + id, created_at: '2024-03-05T10:00:00Z' }));
const a = T.layout(same, 1000, 700, null);
const ys = a.nodes.map((n) => n.y).sort((p, q) => p - q);
const mixed = [
  { id: 1, created_at: '2024-01-01T00:00:00Z' }, { id: 2, created_at: '2024-06-01T00:00:00Z' }, { id: 3 },
].map((n) => ({ category: 'A', preview: 'n', ...n }));
const b = T.layout(mixed, 1000, 700, null);
const byId = Object.fromEntries(b.nodes.map((n) => [n.id, n]));
console.log(JSON.stringify({ ys, xs: a.nodes.map((n) => n.x), undatedRight: byId[3].x >= byId[2].x, firstLeft: byId[1].x < byId[2].x }));
"""
    )
    assert len(set(got["ys"])) == 5
    assert max(got["xs"]) - min(got["xs"]) < 1
    assert got["undatedRight"] and got["firstLeft"]


@needs_node
def test_deterministic_and_the_axis_picks_months_or_years_from_the_span():
    got = _run(
        """
const nodes = build(300, 200);
const one = T.layout(nodes.map((n) => ({ ...n })), 1000, 700, null);
const two = T.layout(nodes.slice().reverse().map((n) => ({ ...n })), 1000, 700, null);
const same = JSON.stringify(one.nodes.map((n) => [n.id, n.x, n.y]).sort((p, q) => p[0] - q[0])) === JSON.stringify(two.nodes.map((n) => [n.id, n.x, n.y]).sort((p, q) => p[0] - q[0]));
const wide = T.layout(build(300, 3000).map((n) => ({ ...n })), 1000, 700, null);
console.log(JSON.stringify({ same, short: one.timeline.unit, shortTicks: one.timeline.ticks.length, wide: wide.timeline.unit, wideTicks: wide.timeline.ticks.length }));
"""
    )
    assert got["same"]
    assert got["short"] == "month" and 5 <= got["shortTicks"] <= 9
    assert got["wide"] == "year" and 7 <= got["wideTicks"] <= 10


@needs_node
def test_a_link_is_an_arc_above_its_notes_with_a_hit_distance_and_box():
    got = _run(
        """
const nodes = build(40, 300).map((n) => ({ ...n }));
const tree = T.layout(nodes, 1000, 700, null);
const [a, b] = [tree.nodes[0], tree.nodes[30]];
const edge = { source: a, target: b, kind: 'link' };
const lo = Math.min(a.y, b.y), box = tree.box(edge);
// Intent moved 2026-12-22: the arcs are scaled to the height the map leaves, not capped at 300, so the apex is the box's own.
const mid = [(a.x + b.x) / 2, (a.y + b.y) / 2 - (lo - box[1])];
console.log(JSON.stringify({ path: tree.path(edge), aboveBox: box[1] < lo, near: tree.dist(edge, a.x, a.y), mid: tree.dist(edge, mid[0], mid[1]), far: tree.dist(edge, a.x, a.y + 900), frame: tree.frame.length, corner: tree.frame.every((p) => p.corner), use: tree.useLinks, arc: !!tree.arc, title: tree.edgeTitle(edge) }));
"""
    )
    assert got["path"].startswith("M") and "C" in got["path"]
    assert got["aboveBox"] and got["near"] < 1 and got["mid"] < 6 and got["far"] > 100
    assert got["frame"] == 2 and got["corner"] and got["use"] and not got["arc"]
    assert "Click to see this connection" in got["title"]


def test_the_picker_the_help_the_bundle_and_the_guide_know_the_timeline():
    html = index_html_text()
    assert '<option value="timeline">Timeline</option>' in html
    help_block = html[html.index('id="graph-layout-help"') :]
    assert "Timeline runs oldest to newest" in help_block[: help_block.index("</div>")]
    assert "/js/graph-timeline.js" in (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert '"timeline"' in (JS / "graph-layout.js").read_text(encoding="utf-8")
    guide = (ROOT / "src" / "tessellate" / "ai" / "help_topics_core_tail.py").read_text(encoding="utf-8")
    assert "Timeline" in guide
