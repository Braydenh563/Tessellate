"""Source text: part of this reads the shipped script, whose effect needs a browser this suite does not run; the landmark pass runs here under node.

L-graph-37: the overview's landmark labels came from a filter and sort over every drawn note on each frame;
they now come from a cached degree order and stop at the quota, with the same notes chosen."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

_JS = Path(__file__).resolve().parent.parent / "frontend/js"
_FRAME = (_JS / "graph-canvas-frame.js").read_text()
_MORE = (_JS / "graph-canvas-frame-more.js").read_text()
#: The cached degree order (frame.js) and the landmark pass that reads it (frame-more.js).
SRC = (_FRAME[_FRAME.index("function gcNameWeight") : _FRAME.index("Object.assign(GC, { gcNameWeight")]
       + _MORE[_MORE.index("  function gcLandmarkCount") : _MORE.index("function gcPaintNodes")])

SCRIPT = r"""
const names = ["gcDotR","GC_KIND_DASH","GC_LABEL_ALL_MAX","GC_LABEL_ALL_SMALL","GC_LABEL_FORCE_MAX","GC_LABEL_HUB_DEGREE","GC_LABEL_LANDMARKS","GC_LABEL_LANDMARK_HUBS","GC_LABEL_LANDMARK_SHARE","GC_LABEL_SPARE_FACTOR","GC_LOD_PX","GC_MIN_DOT_PX"];
const GC = {GC_LABEL_ALL_MAX: 300, GC_LABEL_ALL_SMALL: 20, GC_LABEL_LANDMARKS: 12, GC_LABEL_SPARE_FACTOR: 3, GC_LISTS: new Set(["tree"]), gcNamesItself: () => false};
global.window = {GraphCanvasKit: GC};
const {GC_LABEL_ALL_MAX, GC_LABEL_ALL_SMALL, GC_LABEL_LANDMARKS, GC_LABEL_SPARE_FACTOR} = GC;
const GC_LABEL_HUB_DEGREE = 3, GC_LABEL_LANDMARK_SHARE = 0.3;
eval(process.argv[1] + '; GC.gcAddLandmarkLabels = gcAddLandmarkLabels; GC.gcNameWeight = gcNameWeight;');
const nodes = [], adj = new Map();
for (let i = 0; i < 2000; i++) { nodes.push({id: i, x: 0, y: 0, _dim: i % 7 === 0}); adj.set(i, new Set(Array.from({length: (i * 37) % 11}, (_, j) => j))); }
const s = {dims: {w: 1400, h: 800}, nodes, adj, edges: [], tree: null};
const drawn = nodes.filter((n) => n.id % 5 !== 0);
const f = {s, k: 0.2, labelsOn: true, labelZoom: 1};
const degree = (n) => adj.get(n.id).size;
const expect = drawn.filter((n) => !n._dim && degree(n) >= 2).sort((a, b) => degree(b) - degree(a)).slice(0, 36).map((n) => n.id);
const labelled = [];
GC.gcAddLandmarkLabels(f, labelled, drawn);
const again = [];
GC.gcAddLandmarkLabels(f, again, drawn);
console.log(JSON.stringify({got: labelled.map((n) => n.id), expect, again: again.map((n) => n.id), cap: f.candCap}));
"""


def test_landmarks_match_the_filter_and_sort():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    body = SRC
    run = subprocess.run([node, "-e", SCRIPT, body], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["got"] == out["expect"] == out["again"]
    assert out["cap"] == 12


def test_the_shape_is_not_asked_of_every_note_each_frame():
    """L-graph-37: whether the shape draws straight lines was `s.nodes.some` over
    every note on every hover frame (44 ms self at 4x CPU on 2,000 notes); the
    render keeps it with the node array, and the pass reads that."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = SCRIPT.replace(
        "const s = {dims: {w: 1400, h: 800}, nodes, adj, edges: [], tree: null};",
        "const s = {dims: {w: 1400, h: 800}, nodes, adj, edges: [], tree: null, straightFor: nodes, straightAll: false};"
        " nodes.some = () => { throw new Error('scanned'); };",
    )
    body = SRC
    out = subprocess.run([node, "-e", script, body], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-400:]
    got = json.loads(out.stdout)
    assert got["got"] == got["expect"] == got["again"]



def test_a_hover_frame_orders_only_its_lit_notes():
    """L-graph-37: an over frame draws only the hover's lit notes, so its landmarks are those notes
    sorted, not a walk of the map's whole cached order (the same notes, in the same order)."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = SCRIPT.replace(
        "const f = {s, k: 0.2, labelsOn: true, labelZoom: 1};",
        "const f = {s, k: 0.2, labelsOn: true, labelZoom: 1, over: true};"
        " s._degreeOrder = {nodes, adj, n: nodes.length, e: 0, get order() { throw new Error('walked'); }};",
    )
    body = SRC
    run = subprocess.run([node, "-e", script, body], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["got"] == out["expect"] == out["again"]
