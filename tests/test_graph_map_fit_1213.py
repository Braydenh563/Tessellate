"""Source text: one check reads that the map layout calls the spread, which a node run of the
spread alone cannot show. The map of meaning opens framed and readable (the owner, 2026-12-13: "the map of meaning
doesnt auto fit properly and it is hard to read").

Measured on 41 notes at 2000x1100 with no meaning model: the projection put the notes on 4
points (178 dots on dots), and a panel shown while the notes glided out of the row they waited
in refitted on where they were, 15px from that row, so 22 of 41 opened above the view (3 of 7
runs). Run in node on the real `gcMapSpread` and `gcTreeFrameNodes`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REGIONS = (ROOT / "frontend" / "js" / "graph-canvas-regions.js").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const [d3Path, spread, frame] = process.argv.slice(1);
const sb = { console, Math, Map, Set, Array, Object, Number, JSON, window: {}, graphNodeRadius: (n) => n.r };
vm.createContext(sb);
vm.runInContext(fs.readFileSync(d3Path, "utf8"), sb);
vm.runInContext(spread + frame + "\nthis.spread = gcMapSpread; this.frame = gcTreeFrameNodes;", sb);
const make = () => {
  const nodes = [];
  //: Four points, as the words projection put 41 notes: 8, 11, 11 and 11 on one spot each.
  [[612, 867, 8], [795, 136, 11], [830, 247, 11], [1432, 515, 11]].forEach(([x, y, n]) => {
    for (let i = 0; i < n; i++) nodes.push({ id: nodes.length + 1, x, y, r: 9 });
  });
  return nodes;
};
const nodes = make();
sb.spread(nodes);
let over = 0, far = 0;
for (let a = 0; a < nodes.length; a++) for (let b = a + 1; b < nodes.length; b++) {
  if (Math.hypot(nodes[a].x - nodes[b].x, nodes[a].y - nodes[b].y) < nodes[a].r + nodes[b].r) over++;
}
const home = make();
for (let i = 0; i < nodes.length; i++) far = Math.max(far, Math.hypot(nodes[i].x - home[i].x, nodes[i].y - home[i].y));
const again = make(); sb.spread(again);
const same = again.every((n, i) => n.x === nodes[i].x && n.y === nodes[i].y);
const glide = [{ x: 0, y: 980, _toX: 300, _toY: 100, depth: 2 }, { x: 5, y: 5, depth: 2 }];
const framed = sb.frame({}, glide).map((n) => [n.x, n.y, n.depth]);
console.log(JSON.stringify({ over, far: Math.round(far), same, framed }));
"""


def _fn(name: str) -> str:
    start = REGIONS.index(f"  function {name}(")
    return REGIONS[start : REGIONS.index("\n  }\n", start) + 4]


def _spread_src() -> str:
    start = REGIONS.index("  const GC_MAP_GAP")
    return REGIONS[start : REGIONS.index("  graphLate.mapSpread = gcMapSpread;", start)]


@pytest.fixture(scope="module")
def run() -> dict:
    d3 = str(ROOT / "frontend" / "vendor" / "d3.v7.min.js")
    out = subprocess.run(
        ["node", "-e", SCRIPT, d3, _spread_src(), _fn("gcTreeFrameNodes")],
        capture_output=True, text=True, timeout=60, check=True,
    )
    return json.loads(out.stdout)


@needs_node
def test_stacked_dots_are_spread_apart_near_their_own_point(run) -> None:
    assert run["over"] == 0
    #: The meaning stays: a dot moves about the size of its own clump, not across the map.
    assert run["far"] < 120


@needs_node
def test_the_spread_is_the_same_each_time(run) -> None:
    assert run["same"] is True


@needs_node
def test_a_gliding_map_is_framed_where_its_notes_are_going(run) -> None:
    assert run["framed"] == [[300, 100, 2], [5, 5, 2]]


def test_the_map_layout_spreads_its_placed_notes() -> None:
    popup = (ROOT / "frontend" / "js" / "graph-popup.js").read_text(encoding="utf-8")
    assert "graphLate.mapSpread?.(placed);" in popup
