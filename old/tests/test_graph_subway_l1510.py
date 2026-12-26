"""Pure maths, run in node: Subway routes keep off stations and line names (L-graph-1510).

A link between two stations runs along the channels between the grid's rows and columns, so it passes no
station on the way, and of its channel routes takes one that crosses no line name. A line's name sits in a
band over its block that holds no station and meets no other name.
"""

import pytest

from tests.test_graph_subway_l116 import JS, _run, needs_node

CHECK = """
const res = [];
for (const [n, cats] of [[40, 4], [500, 10], [2000, 12]]) {
  const { nodes, info, links } = build(n, cats);
  const t0 = Date.now();
  const tree = S.layout(nodes.map((x) => ({ ...x })), 1280, 800, info);
  const g = tree.subway.grid, labels = tree.subway.labels;
  const byId = new Map(tree.nodes.map((p) => [p.id, p]));
  let onStation = 0, overName = 0, badAngle = 0, worst = Infinity;
  const segDist = (p, q, x, y) => {
    const dx = q[0] - p[0], dy = q[1] - p[1], len = dx * dx + dy * dy;
    const u = len ? Math.max(0, Math.min(1, ((x - p[0]) * dx + (y - p[1]) * dy) / len)) : 0;
    return Math.hypot(x - (p[0] + u * dx), y - (p[1] + u * dy));
  };
  for (const [a, b] of links) {
    const A = byId.get(a), B = byId.get(b);
    const pts = S.route(A, B, labels, links.length <= 1200);
    const x0 = Math.min(...pts.map((p) => p[0])) - g, x1 = Math.max(...pts.map((p) => p[0])) + g;
    const y0 = Math.min(...pts.map((p) => p[1])) - g, y1 = Math.max(...pts.map((p) => p[1])) + g;
    for (const st of tree.nodes) {
      if (st === A || st === B || st.x < x0 || st.x > x1 || st.y < y0 || st.y > y1) continue;
      for (let i = 1; i < pts.length; i++) {
        const d = segDist(pts[i - 1], pts[i], st.x, st.y);
        worst = Math.min(worst, d);
        if (d < g * 0.4) { onStation++; break; }
      }
    }
    for (let i = 1; i < pts.length; i++) {
      const dx = Math.abs(pts[i][0] - pts[i - 1][0]), dy = Math.abs(pts[i][1] - pts[i - 1][1]);
      if (dx > 1e-9 && dy > 1e-9 && Math.abs(dx - dy) > 1e-6) badAngle++;
      for (const r of labels) if (S.hits(pts[i - 1], pts[i], r)) overName++;
    }
  }
  let nameOnStation = 0, nameOnName = 0;
  for (const r of labels) for (const st of tree.nodes) if (st.x + g * 0.36 > r[0] && st.x - g * 0.36 < r[2] && st.y + g * 0.36 > r[1] && st.y - g * 0.36 < r[3]) nameOnStation++;
  labels.forEach((r, i) => labels.forEach((q, j) => { if (i < j && r[0] < q[2] && q[0] < r[2] && r[1] < q[3] && q[1] < r[3]) nameOnName++; }));
  res.push({ n, links: links.length, onStation, overName, badAngle, worst, nameOnStation, nameOnName, font: tree.subway.font, ms: Date.now() - t0 });
}
console.log(JSON.stringify(res));
"""


@needs_node
@pytest.mark.parametrize("size", [40, 500, 2000])
def test_routes_keep_off_stations_and_names_and_names_keep_off_stations(size):
    row = next(r for r in _run(CHECK) if r["n"] == size)
    assert row["links"] > 0
    assert row["onStation"] == 0, row
    assert row["overName"] == 0, row
    assert row["badAngle"] == 0, row
    assert row["nameOnStation"] == 0 and row["nameOnName"] == 0, row
    assert row["worst"] >= 0.4 * 22
    assert row["ms"] < 1500, row


@needs_node
def test_name_band_reads_at_twelve_pixels_at_the_expected_fit():
    got = _run(
        """
const out = [];
for (const [n, cats] of [[40, 4], [500, 10]]) {
  const { nodes, info } = build(n, cats);
  const tree = S.layout(nodes.map((x) => ({ ...x })), 1280, 800, info);
  const f = tree.frame, w = f[1].x - f[0].x, h = f[1].y - f[0].y;
  const k = Math.min(1, 1280 / w, 800 / h);
  out.push({ n, px: tree.subway.font * k });
}
console.log(JSON.stringify(out));
"""
    )
    for r in got:
        assert r["px"] >= 11, r


def test_the_layout_registry_is_made_before_the_layouts_that_fill_it():
    """`gcLayouts` is one shared name, made by graph-matrix.js alone; the layouts after it add to it."""
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    order = [entries.index(f"/js/graph-{name}.js") for name in ("matrix", "timeline", "subway")]
    assert order == sorted(order)
    for name in ("timeline", "subway"):
        assert "window.gcLayouts = " not in (JS / f"graph-{name}.js").read_text(encoding="utf-8")
