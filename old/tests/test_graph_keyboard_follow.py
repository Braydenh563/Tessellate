"""Source text: the keyboard focus must keep its note on screen, which a unit test reaches only through the function.

L-graph-39 (deep audit 2026-12-06 graph #7): zoomed to about k 4, six of six
arrow-key moves put the focused note outside the canvas and the camera did
not follow (WCAG 2.4.7, 2.4.11). `focusGraphNode` now pans the least that
brings the note inside a margin. Run here in node with a stub camera.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import with_pieces

NODE = shutil.which("node")


def _run(node_xy, transform):
    js = with_pieces("graph.js")
    start = js.index("function focusGraphNode(")
    body = js[start : js.index("\n}\n", start)] + "\n}"
    script = (
        "let graphKeyboardId = null, graphHoveredId = null; const graphAdjacency = new Map();"
        "const applyGraphHighlight = () => {}, gcRequestDraw = () => {}, announce = () => {}, nounCount = (n, w) => `${n} ${w}`;"
        f"const T = {json.dumps(transform)}; const graphSvg = {{ node: () => ({{}}) }}; const graphZoom = {{}};"
        "const d3 = { zoomTransform: () => T }; const graphDims = { w: 800, h: 600 }; const moves = [];"
        "const graphGlide = (svg, zoom, method, args) => moves.push([method, ...args.map((v) => Math.round(v))]);\n"
        + body
        + f"\nfocusGraphNode({{ id: 1, x: {node_xy[0]}, y: {node_xy[1]}, preview: 'A', category: 'B' }}, {{ announceIt: false }});"
        "console.log(JSON.stringify(moves));"
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_note_off_the_right_edge_brings_the_camera_left():
    # Screen x = 300 * 4 + 0 = 1200, past the 800 px canvas: pan by the least that leaves a margin.
    moves = _run((300, 100), {"k": 4, "x": 0, "y": 0})
    assert len(moves) == 1 and moves[0][0] == "translateBy"
    assert moves[0][1] < 0 and moves[0][2] == 0
    assert 1200 + moves[0][1] * 4 <= 800


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_note_in_view_does_not_move_the_camera():
    assert _run((100, 100), {"k": 2, "x": 0, "y": 0}) == []
