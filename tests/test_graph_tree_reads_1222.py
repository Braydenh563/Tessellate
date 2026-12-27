"""Source text: which dots ask for a name and the line style are drawn on a canvas, which node lacks; the shape and the lines run here in node.

The owner, 2026-12-22: "it kinda looks like all the nodes have one which links to the next which links to the
next". A category's notes stood in one row and each line ran through the dots before its own (71 crossings on a
51-note notebook), so siblings read as a chain."""

import json
import math
import re

import pytest

from tests._js_scope import canvas_text
from tests.test_graph_tree_wrap_l100 import JS, ROOT, needs_node

import subprocess

BODY = """
function tree(sizes, W, H, threads) {
  const root = { id: 'root', kids: [] };
  sizes.forEach((n, c) => {
    const cat = { id: 'c' + c, kids: [] };
    for (let i = 0; i < n; i++) cat.kids.push({ id: 'c' + c + 'n' + i, kids: [] });
    root.kids.push(cat);
  });
  for (const [c, n, depth, fan] of threads) {
    let at = root.kids[c].kids[n];
    for (let d = 0; d < depth; d++) { const r = { id: at.id + 'r', kids: [] }; at.kids.push(r); at = r; }
    for (let f = 0; f < fan; f++) at.kids.push({ id: at.id + 'f' + f, kids: [] });
  }
  const laid = d3.hierarchy(root, (d) => d.kids);
  gcLayouts.treeWrap.layout(laid, W, H, 34, 235);
  const nodes = [], links = [];
  laid.each((p) => {
    nodes.push({ id: p.data.id, x: p.y, y: p.x, depth: p.depth, leaf: !p.children });
    if (p.parent) links.push({ from: p.parent.data.id, to: p.data.id, d: gcLayouts.treeWrap.path({ source: { x: p.parent.y, y: p.parent.x }, target: { x: p.y, y: p.x }, route: p.route }) });
  });
  return { nodes, links };
}
"""

UNEVEN = [9, 8, 7, 5, 4, 3, 3, 2, 2, 1]
THREADS = [[0, 0, 3, 0], [1, 2, 0, 2], [3, 1, 1, 0]]


def _tree(sizes, width, height, threads=()):
    from tests.test_graph_tree_wrap_l100 import NODE

    script = "\n".join(
        [
            "globalThis.window = globalThis; window.gcLayouts = {};",
            f"globalThis.d3 = require({json.dumps(str(ROOT / 'frontend/vendor/d3.v7.min.js'))});",
            (JS / "graph-tree-wrap.js").read_text(encoding="utf-8"),
            BODY,
            f"console.log(JSON.stringify(tree({json.dumps(sizes)}, {width}, {height}, {json.dumps(list(threads))})));",
        ]
    )
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


def _points(d: str):
    """The path's points, its curves sampled."""
    out = []
    for op, body in re.findall(r"([MLQC])([^MLQC]+)", d):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", body)]
        ends = list(zip(nums[::2], nums[1::2]))
        if op in "ML":
            out += ends
            continue
        hull = [out[-1], *ends]
        for step in range(1, 9):
            pts = hull
            while len(pts) > 1:
                pts = [(a[0] + (b[0] - a[0]) * step / 8, a[1] + (b[1] - a[1]) * step / 8) for a, b in zip(pts, pts[1:])]
            out.append(pts[0])
    return out


def _gap(p, a, b):
    """How far the point `p` is from the piece a to b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    size = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / size)) if size else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


@needs_node
@pytest.mark.parametrize("size", [(1982, 790), (1232, 689), (816, 480), (362, 400)])
def test_no_line_passes_through_another_dot(size):
    got = _tree(UNEVEN, *size, THREADS)
    for link in got["links"]:
        line = _points(link["d"])
        for node in got["nodes"]:
            if node["id"] in (link["from"], link["to"]):
                continue
            near = min(_gap((node["x"], node["y"]), a, b) for a, b in zip(line, line[1:]))
            assert near > 10, (link["from"], link["to"], node["id"], round(near, 1))


@needs_node
def test_a_category_is_never_one_row_of_notes():
    """The widest canvas asks for the fewest rows; three notes or more still stand two to a column."""
    got = _tree(UNEVEN, 5000, 500)
    for cat, count in enumerate(UNEVEN):
        notes = [n for n in got["nodes"] if n["id"].startswith(f"c{cat}n")]
        rows = {round(n["y"], 3) for n in notes}
        assert count < 3 or len(rows) >= 2, (cat, count, rows)


@needs_node
def test_a_reply_stands_on_from_its_note_and_its_line_is_no_bracket():
    got = _tree(UNEVEN, 1232, 689, THREADS)
    at = {n["id"]: n for n in got["nodes"]}
    replies = [link for link in got["links"] if at[link["to"]]["depth"] > 2]
    assert len(replies) == 6
    for link in got["links"]:
        assert at[link["to"]]["x"] > at[link["from"]]["x"]
        assert ("C" in link["d"]) == (link in replies), link
    styles = canvas_text().split("GC_EDGE_STYLES = {", 1)[1].split("};", 1)[0]
    assert re.search(r"filing: \{[^}]*dash: null", styles), "filing is a solid line"
    assert re.search(r"thread: \{[^}]*dash: \[", styles), "a reply is a dashed one"


@needs_node
def test_columns_have_a_names_room_at_the_zoom_they_are_framed_at():
    """1232 by 689 is the part of a 1440x900 window the tree is framed in; a name cut to 30 is up to 232 px."""
    got = _tree(UNEVEN, 1232, 689, THREADS)
    notes = [n for n in got["nodes"] if n["depth"] == 2]
    xs = sorted({round(n["x"], 3) for n in notes})
    ys = [n["y"] for n in got["nodes"]]
    k = 669 / (max(ys) - min(ys) + 80)
    assert len(xs) > 1 and k >= 0.4
    assert min(b - a for a, b in zip(xs, xs[1:])) * k >= 260
    rows = sorted({round(n["y"], 3) for n in notes if n["id"].startswith("c1n")})
    assert min(b - a for a, b in zip(rows, rows[1:])) * k >= 14


def test_every_dot_of_a_tree_asks_for_its_name():
    body = canvas_text().split("function gcAddLandmarkLabels(", 1)[1].split("\n}\n", 1)[0]
    ask = body.index('if (GC_LISTS.has(s.layoutKind)) return gcAddEveryLabel(f, labelled, drawn);')
    assert 'GC_LISTS = new Set(["tree", "treemap"])' in canvas_text()
    assert ask < body.index("gcLandmarkCount(")
    every = canvas_text().split("function gcAddEveryLabel(", 1)[1].split("\n}\n", 1)[0]
    assert "for (const node of drawn) if (!node._dim" in every
