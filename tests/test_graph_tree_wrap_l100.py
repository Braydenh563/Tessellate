"""Source text: the drawing is measured in the browser sweep; the column maths runs here in node.

L-graph-100: the tree follows the canvas. A wide canvas gets a wide drawing (long lists wrapped into
columns), a tall one still grows down. The maths is pure (`gcLayouts.treeWrap.layout`, graph-tree-wrap.js) and
runs in node over the vendored d3."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

BODY = """
function run(n, cats, W, H) {
  const root = { id: 'root', kids: [] };
  for (let c = 0; c < cats; c++) root.kids.push({ id: 'c' + c, kids: [] });
  for (let i = 0; i < n; i++) root.kids[i % cats].kids.push({ id: 'n' + i, kids: [] });
  const laid = d3.hierarchy(root, (d) => d.kids);
  gcLayouts.treeWrap.layout(laid, W, H, 34, 235);
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  const seen = new Set();
  laid.each((p) => { x0 = Math.min(x0, p.y); x1 = Math.max(x1, p.y); y0 = Math.min(y0, p.x); y1 = Math.max(y1, p.x); seen.add(Math.round(p.y) + ':' + Math.round(p.x)); });
  return { w: x1 - x0, h: y1 - y0, distinct: seen.size, count: laid.descendants().length };
}
"""


def _run(call: str):
    script = "\n".join(
        [
            "globalThis.window = globalThis; window.gcLayouts = window.gcLayouts || {};",
            f"globalThis.d3 = require({json.dumps(str(ROOT / 'frontend/vendor/d3.v7.min.js'))});",
            (JS / "graph-tree-wrap.js").read_text(encoding="utf-8"),
            BODY,
            f"console.log(JSON.stringify({call}));",
        ]
    )
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_wide_canvas_gets_a_wide_tree():
    got = _run("run(36, 7, 1422, 801)")
    assert got["w"] / got["h"] >= 1.2, got
    assert got["distinct"] == got["count"], "two nodes on one spot"


@needs_node
def test_tall_canvas_still_grows_down():
    got = _run("run(36, 7, 390, 800)")
    assert got["h"] > got["w"] * 1.5, got


@needs_node
def test_many_notes_never_share_a_spot():
    got = _run("run(500, 12, 1422, 801)")
    assert got["distinct"] == got["count"], got


def test_bundle_and_layout_call_it():
    assert "gcLayouts.treeWrap.layout(" in (JS / "graph-layout.js").read_text(encoding="utf-8")
    assert "/js/graph-tree-wrap.js" in (JS / "lazy-entries.js").read_text(encoding="utf-8")
