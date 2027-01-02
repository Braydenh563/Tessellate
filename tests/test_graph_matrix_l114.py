"""Source text: the drawing needs a canvas, so the picker and the bundle are read as data (the browser sweep measures the rest).

L-graph-114: the Matrix layout, notes along both axes and a filled square per link.

The maths is pure (`gcLayouts.matrix.layout`, graph-matrix.js) and runs here in node, as does the
saved choice; the picker's options and the lazy bundle are read as data. The drawing itself is
measured in a browser sweep, not here.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import index_html_text
from tests._guide import guide as page
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _run(body: str):
    script = "\n".join(
        [
            "globalThis.window = globalThis;",
            (JS / "graph-matrix.js").read_text(encoding="utf-8"),
            """
function build(n, cats, linkEvery) {
  const nodes = [];
  for (let i = 0; i < n; i++) nodes.push({ id: i + 1, category: 'C' + (i % cats), preview: 'Note ' + i });
  const degree = new Map(), near = new Map();
  const touch = (a, b) => { degree.set(a, (degree.get(a) || 0) + 1); if (!near.has(a)) near.set(a, new Set()); near.get(a).add(b); };
  const links = [];
  for (let i = 0; i < n; i += 1) for (let j = i + 1; j < n; j += linkEvery) if ((i * 7 + j) % 5 === 0) { links.push([i + 1, j + 1]); touch(i + 1, j + 1); touch(j + 1, i + 1); }
  return { nodes, info: { degree, near }, links };
}
const M = window.gcLayouts.matrix;
""",
            body,
        ]
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_node
def test_cells_sit_on_the_diagonal_clustered_then_by_degree():
    got = _run(
        """
const { nodes, info } = build(40, 3, 3);
const tree = M.layout(nodes.map((n) => ({ ...n })), 1000, 700, info);
console.log(JSON.stringify({ mode: tree.matrix.mode, pts: tree.nodes.map((n) => [n.id, n.category, n.x, n.y, info.degree.get(n.id) || 0]) }));
"""
    )
    assert got["mode"] == "cells"
    pts = got["pts"]
    assert len(pts) == 40
    assert all(p[2] == p[3] for p in pts)
    assert len({p[2] for p in pts}) == 40, "two notes share a cell"
    cats = [p[1] for p in pts]
    # a category is one run, never split
    assert len([i for i in range(1, 40) if cats[i] != cats[i - 1]]) == len(set(cats)) - 1
    for cat in set(cats):
        degs = [p[4] for p in pts if p[1] == cat]
        assert degs == sorted(degs, reverse=True)


@needs_node
def test_a_link_is_two_filled_squares_inside_the_grid_and_not_over_each_other():
    got = _run(
        """
const { nodes, info } = build(40, 3, 3);
const tree = M.layout(nodes.map((n) => ({ ...n })), 1000, 700, info);
const byId = new Map(tree.nodes.map((n) => [n.id, n]));
const seen = new Set(); let overlap = 0, out = 0, hit = 0;
for (const n of nodes) for (const id of info.near.get(n.id) || []) {
  if (n.id > id) continue;
  const edge = { source: byId.get(n.id), target: byId.get(id), kind: 'link' };
  for (const r of M.cellRects(edge.source, edge.target)) {
    const key = Math.round(r[0]) + ',' + Math.round(r[1]);
    if (seen.has(key)) overlap++; seen.add(key);
    if (r[0] < 0 || r[1] < 0 || r[0] + r[2] > tree.matrix.extent || r[1] + r[3] > tree.matrix.extent) out++;
  }
  const c = edge.source.x, d = edge.target.y;
  if (tree.dist(edge, c, d) === 0 && tree.dist(edge, edge.target.x, edge.source.y) === 0 && tree.dist(edge, -500, -500) > 100) hit++;
}
console.log(JSON.stringify({ overlap, out, hit, seen: seen.size, path: tree.path({ source: byId.get(1), target: byId.get(5) }) }));
"""
    )
    assert got["overlap"] == 0 and got["out"] == 0
    assert got["hit"] > 0 and got["seen"] == 2 * got["hit"]
    assert got["path"].count("M") == 2


@needs_node
def test_over_the_cap_it_groups_by_category_and_says_so_with_nothing_dropped():
    got = _run(
        """
const { nodes, info, links } = build(500, 8, 7);
const tree = M.layout(nodes.map((n) => ({ ...n })), 1000, 700, info);
const m = tree.matrix;
const pts = tree.nodes.map((n) => n.x + ',' + n.y);
const sum = m.counts.flat().reduce((a, b) => a + b, 0);
const trace = m.counts.reduce((a, row, i) => a + row[i], 0);
console.log(JSON.stringify({ mode: m.mode, blocks: m.blocks.length, n: tree.nodes.length, unique: new Set(pts).size, sum, trace, links: links.length, said: tree.matrix.links, line: M.line({ tree }), useLinks: tree.useLinks, d: tree.dist({ source: tree.nodes[0], target: tree.nodes[1] }, 0, 0) }));
"""
    )
    assert got["mode"] == "groups" and got["blocks"] == 8
    assert got["n"] == 500 and got["unique"] == 500, "every note keeps a place of its own"
    assert got["said"] == got["links"]
    assert got["sum"] == 2 * got["links"] - got["trace"]  # a pair fills two squares, or one on the diagonal
    assert "500 notes" in got["line"] and "grouped by category" in got["line"]
    assert got["useLinks"] is False and got["d"] is None  # Infinity does not survive JSON: no single line is hit


@needs_node
def test_many_categories_fold_into_one_named_other_and_2000_notes_lay_out_fast():
    got = _run(
        """
const { nodes, info } = build(2000, 90, 40);
const t0 = performance.now();
const tree = M.layout(nodes.map((n) => ({ ...n })), 1000, 700, info);
const ms = performance.now() - t0;
console.log(JSON.stringify({ ms, blocks: tree.matrix.blocks.length, last: tree.matrix.blocks.at(-1).category, total: tree.matrix.blocks.reduce((a, b) => a + b.count, 0), a: JSON.stringify(tree.nodes.map((n) => [n.x, n.y])) === JSON.stringify(M.layout(nodes.map((n) => ({ ...n })), 1000, 700, info).nodes.map((n) => [n.x, n.y])) }));
"""
    )
    assert got["blocks"] == 40 and got["last"] == "Other categories" and got["total"] == 2000
    assert got["ms"] < 100, got["ms"]
    assert got["a"], "the same notebook is the same matrix"


def test_the_picker_the_help_the_bundle_and_the_guide_know_the_matrix():
    """The picker's options against what the app keeps, what the graph's bundle brings in and what the Guide lists."""
    select = index_html_text().split('title="How the map is laid out">')[1].split("</select>")[0]
    options = dict(re.findall(r'<option value="(\w+)">([^<]+)</option>', select))
    assert options["matrix"] == "Matrix"

    #: A saved choice survives a reload: `graphLayout` keeps every value the picker can give it.
    scenes = re.search(r"^graphLayout\.scenes = .*;$", (JS / "graph-layout.js").read_text(encoding="utf-8"), re.M).group(0)
    stands = "let saved; const window = {}, prefs = { get: () => saved };\n" + scenes
    kept = run(function("graph-layout.js", "graphLayout"), stands, f"return {json.dumps(list(options))}.map((v) => {{ saved = v; return graphLayout(); }});")
    assert kept == list(options)

    #: The file that registers the layout is one the graph's bundle loads.
    bundle = json.loads(re.search(r"^  graph: (\[[^\]]*\])", (JS / "lazy-entries.js").read_text(encoding="utf-8"), re.M).group(1))
    files = [JS / path.removeprefix("/js/") for path in bundle if path.startswith("/js/")]
    registers = [f.read_text(encoding="utf-8") for f in files if "gcLayouts.matrix = {" in f.read_text(encoding="utf-8")]
    assert run("\n".join(registers), "globalThis.window = globalThis;", "return typeof window.gcLayouts?.matrix?.layout;") == "function"

    #: The Guide names every layout the picker offers ("Web" is the force layout's label).
    listed = page("graph-controls").split("Layout, in the bar: ")[1].split("\n")[0]
    #: The 3D scenes (`graphLayout.scenes`) go under one name, "a 3D scene".
    assert [label for value, label in options.items() if label not in listed and f'"{value}"' not in scenes] == []
    assert "a 3D scene" in listed
    assert "Matrix lists" in page("graph-lines")
