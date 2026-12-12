"""L-graph-66: a drag repaints only what moves, over a layer of the rest painted once.

Measured before (`dragperf.js` in the agent's scratch dir: CDP CPU throttle 4x,
1440x900, one note dragged 60 steps): every drag frame painted the whole map,
p50 117 ms and 128 long tasks on 2,000 notes. Every note but the one in hand,
its carried group and their neighbours is frozen for the drag, so the rest is
painted once (`gcDragStill`, paint mode "still") and each frame copies it.
"""

import json
import re
import shutil
import subprocess

import pytest
from tests._js_scope import canvas_text

CANVAS = canvas_text()


def _function(name: str) -> str:
    found = re.search(rf"\nfunction {name}\(", CANVAS)
    assert found, f"{name} is not in the canvas renderer"
    start = found.start() + 1
    return CANVAS[start : CANVAS.index("\n}\n", start) + 2]


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_drag_paints_the_still_layer_once_and_leaves_out_what_moves() -> None:
    script = (
        "const d3 = { zoomIdentity: { k: 1, x: 0, y: 0 } }; const gcTokens = {};\n"
        "let paints = 0; const modes = [];\n"
        "function gcPaintLayer(s, mode) { paints += 1; modes.push(mode + ':' + [...s.dragMoving].sort().join(',')); return { canvas: {}, pad: { x: 0, y: 0 } }; }\n"
        + _function("gcDragStill")
        + r"""
const a = { id: 'a' }, b = { id: 'b' }, c = { id: 'c' }, d = { id: 'd' }, e = { id: 'e' };
const s = { nodes: [a, b, c, d, e], edges: [], dims: { w: 800, h: 600 }, dpr: 1, transform: { k: 1, x: 0, y: 0 },
  adj: new Map([['a', new Set(['b'])], ['b', new Set(['a', 'c'])], ['c', new Set(['b'])], ['d', new Set(['e'])], ['e', new Set(['d'])]]),
  dragNode: a, dragGroup: [{ node: d }] };
const first = gcDragStill(s);
for (let i = 0; i < 59; i++) gcDragStill(s);
const sameCamera = paints;
s.transform = { k: 1, x: 40, y: 0 };
gcDragStill(s);
console.log(JSON.stringify({ sameCamera, afterPan: paints, modes, moving: [...first.moving].sort() }));
"""
    )
    out = _run(script)
    assert out["sameCamera"] == 1, out  # sixty frames, one paint
    assert out["afterPan"] == 2, out  # a camera move paints it again
    assert out["moving"] == ["a", "b", "d", "e"], out  # the note, its group, their neighbours
    assert out["modes"][0] == "still:a,b,d,e", out


def test_a_drag_frame_copies_the_still_layer_and_paints_only_what_moves() -> None:
    draw = _function("gcDraw")
    assert "gcDragStill(s)" in draw and "gcDragBlit(s, drag)" in draw, "a drag frame copies the still layer"
    edges = _function("gcDrawEdges")
    assert "f.moving.has(a.id) || f.moving.has(b.id)" in edges, "a drag frame strokes only the lines that move"
    nodes = _function("gcCollectNodes")
    assert "moving.has(node.id) || node === s.dropTarget" in nodes, "a drag frame paints only the notes that move"


def test_the_scene_layers_still_read_the_crowding_only_the_still_layer_does_not() -> None:
    """L-graph-65's dot shrink reads the crowding from every frame but a hover and the drag's still
    layer (which leaves the moving notes out). Skipping every layer paint left k 1 on 2,000 notes
    with 1 name instead of 12: the map paints through the rest layer at rest."""
    nodes = _function("gcCollectNodes")
    assert re.search(r'if \(!over && s\.paintMode !== "still"\) \{\s*s\.dotCover =', nodes)
