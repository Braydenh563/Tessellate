"""Source text: the second check greps graph*.js, since no run can show that no other reader of
the line cache is left. Every line a tree, radial or arc draws ends on a dot it draws (the owner, 2026-12-13: "some
lines dont match up, there are some random lines around").

Run in node on the real `layoutHierarchy` and `gcTreePath`: 41 notes in six categories with
three reply threads. The cause was the line cache: rebuilt only while a glide ran, and a line
outside the view skipped before that, so a Spread change then Fit left 13 drawn lines up to 628 units
from their dots in Arc (measured in the app at 2000x1100). The cache is now keyed by the two ends.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
FRAME = (ROOT / "frontend" / "js" / "graph-canvas-frame.js").read_text(encoding="utf-8")

SCRIPT = r"""
const fs = require("fs"), path = require("path"), vm = require("vm");
const root = process.argv[1], treePath = process.argv[2];
class Path2D { constructor(d) { this.d = d; } }
const sb = { console, Math, Map, Set, Array, Object, Number, JSON, Path2D, gcLayouts: {} };
sb.window = sb;
vm.createContext(sb);
vm.runInContext(fs.readFileSync(path.join(root, "vendor", "d3.v7.min.js"), "utf8"), sb);
vm.runInContext(fs.readFileSync(path.join(root, "js", "graph-tree-wrap.js"), "utf8"), sb);
vm.runInContext(fs.readFileSync(path.join(root, "js", "graph-layout.js"), "utf8"), sb);
vm.runInContext(treePath, sb);
const sizes = [8, 6, 8, 6, 2, 11];
const notes = [];
sizes.forEach((n, c) => { for (let i = 0; i < n; i++) notes.push({ id: notes.length + 1, category: "c" + c, preview: "n" }); });
notes[1].parent_id = 1; notes[2].parent_id = 2; notes[24].parent_id = 24;
const out = {};
const near = (p, x, y) => Math.abs(p[0] - x) < 1e-6 && Math.abs(p[1] - y) < 1e-6;
const ends = (d) => { const n = d.match(/-?[\d.]+(?:e-?\d+)?/g).map(Number); return [n.slice(0, 2), n.slice(-2)]; };
for (const kind of ["tree", "radial", "arc"]) {
  const t = sb.layoutHierarchy(notes.map((n) => ({ ...n })), kind, 2000, 1000, null, { spread: 50, gravity: 50 });
  const drawn = new Set(t.nodes);
  const s = { tree: t };
  let off = 0, stale = 0;
  const check = () => {
    for (const e of t.links) {
      if (!drawn.has(e.source) || !drawn.has(e.target)) { off++; continue; }
      if (kind === "radial") { sb.gcTreePath(s, e); continue; }
      const [a, b] = ends(sb.gcTreePath(s, e).d);
      if (!near(a, e.source.x, e.source.y) || !near(b, e.target.x, e.target.y)) stale++;
    }
  };
  check();
  //: A glide: every dot moves, the lines are asked for again (a line skipped mid-glide included).
  for (const n of t.nodes) { n.x += 37; n.y -= 11; }
  check();
  out[kind] = { links: t.links.length, dots: t.nodes.length, off, stale };
}
console.log(JSON.stringify(out));
"""


def _tree_path_source() -> str:
    start = FRAME.index("  function gcTreePath(")
    return FRAME[start : FRAME.index("\n  }\n", start) + 4]


@needs_node
def test_every_tree_radial_and_arc_line_ends_on_a_drawn_dot():
    run = subprocess.run(
        ["node", "-e", SCRIPT, str(ROOT / "frontend"), _tree_path_source()],
        capture_output=True, text=True, timeout=60, check=True,
    )
    out = json.loads(run.stdout.strip().splitlines()[-1])
    for kind, got in out.items():
        assert got["links"] == got["dots"] - 1, (kind, got)
        assert got["off"] == 0, (kind, got)
        assert got["stale"] == 0, (kind, got)


def test_a_tree_line_is_drawn_only_through_its_end_keyed_cache():
    """No reader of `_path2d` outside `gcTreePath`: a line drawn from the cache bypassing its
    ends check is how the stale lines came back."""
    js = ROOT / "frontend" / "js"
    readers = [
        p.name for p in js.glob("graph*.js")
        if re.search(r"_path2d(?!\s*=)", p.read_text(encoding="utf-8").replace(_tree_path_source(), ""))
    ]
    assert readers == [], readers
    assert "pathsStale" not in "".join(p.read_text(encoding="utf-8") for p in js.glob("graph-canvas*.js")).replace(
        "a `pathsStale` flag", ""
    )
