"""Source text: which lines block a name is decided on a measured canvas, which no unit route
renders; the real `gcLineGrid` is run in node.

L-graph-86 (the owner, 2026-12-13: the Map of meaning "is hard to read"): on 41 notes at 1920x1080
the map seated 10 of 15 wanted names. Measured: each name had one place, beside its dot as in a
tree's rows, and 5 found it taken. The map is a web: its names get the web's places, and keep off
the lines within a group. A note stands in its group (`_bridgeCat`), so a line between two groups is
drawn quiet (`gcEdgeLook`'s `_cross`, half the map's line strength past the contrast floor) and is
not filed as a label blocker: a name seats over it on its plate.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
RENDER = (JS / "graph-canvas-render.js").read_text(encoding="utf-8")
CANVAS = (JS / "graph-canvas.js").read_text(encoding="utf-8")
MORE = (JS / "graph-canvas-frame-more.js").read_text(encoding="utf-8")
FRAME = (JS / "graph-canvas-frame.js").read_text(encoding="utf-8")


def test_a_map_name_has_the_web_places_and_keeps_off_lines() -> None:
    assert "const beside = Boolean(s.tree) && !s.tree.map && !s.tree.radial" in MORE
    assert "const lineless = Boolean(over || (s.tree && !s.tree.map) ||" in MORE


def test_a_line_between_map_groups_is_fainter_past_the_floor() -> None:
    assert "alpha *= s.tree?.map ? (bucket.quiet ? 0.3 : 0.6) : 1;" in FRAME
    assert "path: new Path2D(), quiet, len: 0 };" in FRAME


def test_a_map_note_stands_in_its_group() -> None:
    assert "const [shape, mapTopic] = [s.tree ? null : gcShape(s), gcMapTopics(s.tree)];" in RENDER
    # 16726ede moved the choice into `gcBridgeCat` (renderGraphCanvas back under its seed).
    assert "node._bridgeCat = gcBridgeCat(s, node, mapTopic);" in RENDER
    assert "if (mapTopic) return mapTopic.get(String(node.id)) ?? null;" in RENDER


SCRIPT = r"""
const vm = require("vm");
const sb = { GC: { gcVisibleAtTime: () => true }, gcBowPoint: () => ({ x: 0, y: 0 }) };
vm.createContext(sb);
vm.runInContext("const GC_LINE_CELL = 48;\n" + process.argv[1] + "\nthis.gcLineGrid = gcLineGrid;", sb);
const a = { x: 0, y: 0, _bridgeCat: "t1" }, b = { x: 40, y: 0, _bridgeCat: "t1" }, c = { x: 0, y: 40, _bridgeCat: "t2" };
const edges = [{ kind: "similar", source: a, target: b }, { kind: "similar", source: a, target: c }];
const count = (s) => [...sb.gcLineGrid(s, false).cells.values()].reduce((n, l) => n + l.length / 4, 0);
console.log(JSON.stringify([
  count({ nodes: [a, b, c], edges, tree: { map: true } }),   // map: the line between groups is not filed
  count({ nodes: [a, b, c], edges, tree: null }),            // force: both are, as before
]));
"""


def _grid() -> str:
    start = CANVAS.index("  function gcLineGrid(")
    return CANVAS[start : CANVAS.index("\n  }\n", start) + 4]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_line_between_map_groups_does_not_block_a_name() -> None:
    run = subprocess.run(["node", "-e", SCRIPT, _grid()], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(run.stdout) == [1, 2]
