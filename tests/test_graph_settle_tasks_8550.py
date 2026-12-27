"""Source text: part of this reads the shipped scripts, whose timing needs a browser this suite does not run; the
functions themselves run here under node.

L-graph-8550: with 3,000 notes the settle after opening Graph held the main thread in 50 to 250 ms tasks: the
degree order compared stamps with `localeCompare`, a sliced seating cut and measured every name in one go and
placed them all in one more, and the corner map redrew 600 line elements inside the map's own frame."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

_JS = Path(__file__).resolve().parent.parent / "frontend/js"
_FRAME = (_JS / "graph-canvas-frame.js").read_text(encoding="utf-8")
_MORE = (_JS / "graph-canvas-frame-more.js").read_text(encoding="utf-8")
_MINI = (_JS / "graph-minimap.js").read_text(encoding="utf-8")


def _function(src: str, name: str, indent: str = "  ") -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index(f"\n{indent}}}\n", start)] + f"\n{indent}}}\n"


def _node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-600:]
    return json.loads(run.stdout)


def test_the_degree_order_is_links_then_newest_without_a_collator() -> None:
    out = _node(_function(_FRAME, "gcDrawnOrder") + r"""
const stamp = (d) => `2026-01-${String(d).padStart(2, "0")}T00:00:00`;
const nodes = Array.from({ length: 28 }, (_, i) => ({ id: i, links: i % 3, created_at: stamp((i * 11) % 28 + 1) }));
const want = nodes.slice().sort((a, b) => b.links - a.links || b.created_at.localeCompare(a.created_at)).map((n) => n.id);
String.prototype.localeCompare = () => { throw new Error("collator"); };
const got = gcDrawnOrder(nodes, (n) => n.links);
console.log(JSON.stringify({ want, got: got.order.map((n) => n.id), degrees: got.degrees }));
""")
    assert out["got"] == out["want"]
    assert out["degrees"] == sorted(out["degrees"], reverse=True)


def test_the_boxes_are_built_in_as_many_goes_as_the_slice_allows() -> None:
    out = _node(_function(_MORE, "gcNamePlace") + _function(_MORE, "gcLabelItems") + r"""
let cuts = 0;
const GC = { gcNamePad: () => 2, gcLabelText: (n) => (cuts += 1, `n${n.id}`), gcLabelWidth: () => 40, gcNameTall: () => 6 };
const gcPhoneMap = () => false, gcDotR = () => 5, gcLabelRooms = () => new Map(), gcLabelAlts = () => [], gcNamedAnyway = () => false;
const seatable = Array.from({ length: 40 }, (_, i) => ({ id: i, x: i * 100, y: 0 }));
const f = { s: {}, k: 1 };
const queued = () => ({ items: [], made: 0, at: new Map(), seatable, labelRank: () => 2, forceHits: true, landmarkIds: new Set() });
const whole = gcLabelItems(f, seatable, seatable, {}, 12, false, queued());
const held = queued();
let goes = 0, items = null, most = 0;
while (!items && goes < 200) {
  const before = cuts;
  let asked = 0;
  items = gcLabelItems(f, seatable, seatable, {}, 12, false, held, () => ++asked >= 1);
  [most, goes] = [Math.max(most, cuts - before), goes + 1];
}
console.log(JSON.stringify({ goes, most, same: JSON.stringify(items) === JSON.stringify(whole), n: whole.length, stood: held.at.get(7) }));
""")
    assert out["same"] and out["n"] == 40
    assert out["stood"] == [700, 0], "where a dot stood when its box was made, which a moving map carries the box from"
    assert out["most"] == 1 and out["goes"] > 40, out


def test_a_sliced_seating_hands_its_timer_to_the_placing_too() -> None:
    """The placing reads `job.slice.pause`; the run set its timer only on the steps before it."""
    out = _node(_function(_MORE, "gcSeatStart") + r"""
const GC_SEAT_SLICE_MS = 16;
const GC = { gcFitWhenSeated() {} }, gcRequestDraw = () => {};
let handed = null;
const gcSeatStep = (job, pause) => { handed = job.slice.pause === pause && typeof pause === "function"; job.placed = []; return true; };
global.setTimeout = (fn) => fn();
gcSeatStart({ s: { nodes: [] }, f: { k: 1, t: {} }, blocked: [], slice: { pause: () => false }, book: {} }, "sig");
console.log(JSON.stringify({ handed }));
""")
    assert out["handed"] is True


def test_while_the_dots_settle_the_corner_map_draws_one_line_element_outside_the_frame() -> None:
    links = _MINI[_MINI.index("graphMinimapPaint.links = ") : _MINI.index("\n};\n", _MINI.index("graphMinimapPaint.links = ")) + 4]
    out = _node(_function(_MINI, "graphMinimapQueuePaint", "") + r"""
const graphMinimapPaint = () => { painted.push(inFrame ? "frame" : "task"); graphMinimapQueued = 0; };
""" + links + r"""
let counts = [], painted = [], inFrame = false, graphMinimapQueued = 0, graphMinimapStale = false;
graphMinimapPaint.at = (n) => n;
const graphMinimapChildren = (_g, count) => (counts.push(count), Array.from({ length: count }, () => ({})));
const graphMinimapSet = () => {};
global.GraphCanvasKit = { gcBowPoint: () => ({ x: 0, y: 0 }), gcCurvedLinks: () => false };
const edges = Array.from({ length: 50 }, (_, i) => ({ source: { x: i, y: 0 }, target: { x: 0, y: i } }));
const graphMinimapCanShow = () => true;
const frames = [], tasks = [];
global.requestAnimationFrame = (fn) => frames.push(fn);
global.setTimeout = (fn) => tasks.push(fn);
let gcTab;
for (const layoutRunning of [true, false]) {
  gcTab = { edges, tree: null, layoutRunning };
  graphMinimapPaint.links({}, (x, y) => [x, y], 1);
  graphMinimapQueuePaint();
  inFrame = true; frames.splice(0).forEach((fn) => fn());
  inFrame = false; tasks.splice(0).forEach((fn) => fn());
}
console.log(JSON.stringify({ counts, painted }));
""")
    assert out["counts"] == [1, 50]
    assert out["painted"] == ["task", "frame"]
