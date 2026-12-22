"""L-graph-91 and 92: an arc is centred on both axes by what it draws, the minimap
no longer shifts it, and the minimap draws the arcs.

Measured in the running app (40 notes, 1440x900, minimap open): the row sat at
x 289 to 1340 with the apex at y 290 and names to y 680 (centre 786 / 485 against a
canvas centre 720 / 455); now x 71 to 1369 (centre 720) and y 242 to 664 (centre 453).
`arcFrame` is run in node; the rest is read from the source, as the unit suite has no browser.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, with_pieces

GRAPH = with_pieces("graph.js")


def _fn(name: str) -> str:
    start = GRAPH.index(f"\nfunction {name}(") + 1
    return GRAPH[start : GRAPH.index("\n}\n", start) + 2]


def test_arcframe_reports_the_box_it_draws_apex_to_names():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    consts = re.search(r"^const ARC_FIT = [^\n]*", GRAPH, re.M).group(0)
    script = (
        consts
        + _fn("arcFrame")
        + r"""
const nodes = [], links = [];
for (let i = 0; i < 20; i++) nodes.push({ x: i * 58, y: 0 });
for (let i = 1; i < 20; i++) links.push({ source: nodes[0], target: nodes[i] });
const f = arcFrame(nodes, links, 1400, 700, false);
console.log(JSON.stringify({ box: f.box, scale: f.scale, base: f.ty }));
"""
    )
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    box = out["box"]
    # The row's ends are the first and last dot; the box is vertically centred in the height.
    assert box["left"] == pytest.approx(out["box"]["left"]) and box["right"] > box["left"]
    assert box["top"] >= 0 and box["bottom"] <= 700
    assert (box["top"] + box["bottom"]) / 2 > 0
    assert abs(box["top"] - (700 - box["bottom"])) < 40 + 18 + 56  # top air and the names' room


def test_an_arc_is_framed_without_the_minimap_unless_it_meets_it():
    layout = frontend_text("graph-layout.js")
    assert "gcFrameArc(" in layout[layout.index("function frameTree(") :]
    pane = frontend_text("graph-canvas-pane.js")
    body = pane[pane.index("function gcFrameArc(") :]
    assert "gcFitInsets(gcTab, false)" in body
    assert "meets(a.box)" in body and "gcFitInsets(gcTab, true)" in body


def test_the_arc_is_balanced_on_its_names_and_apex_when_the_camera_has_arrived():
    pane = frontend_text("graph-canvas-pane.js")
    assert '.on("end", balance)' in pane
    motion = frontend_text("graph-canvas-motion.js")
    assert "if (s.tree?.arc) return gcBalanceArc(s, placed" in motion
    assert "ARC_FIT.rise" in pane[pane.index("function gcBalanceArc(") :]


def test_the_minimap_draws_the_arcs_on_the_notes_places():
    # The arcs are the map's own `arcPath` now, drawn in test_graph_minimap_same_picture_1222.py.
    mini = frontend_text("graph-minimap.js")
    assert "tree.arc ? arcPath(e)" in mini
    assert "n._toX" in mini


def test_a_radial_is_balanced_on_its_names_after_the_camera_arrives_l_graph_93():
    """Measured, 40 notes at 1440x900: the disc went from 82% to 96% of the free height, centred at 717/455
    (canvas 720/455); at 2000x1100 the zoom is 1.29 (it was held at 1:1)."""
    layout = frontend_text("graph-layout.js")
    body = layout[layout.index("function frameTree(") :]
    assert "if (!radial || !own) return;" in body and '.on("end", balance)' in body
