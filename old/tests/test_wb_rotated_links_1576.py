"""Source text: the link and outline code is cut out of the files and run in node, because a browser is not here. L-whiteboard-1576: links on shapes turned before the rotated-frame fix (L-whiteboard-1575) kept their ends; a group's
member outlines turn with their shapes.

Before 1575 a link stored its end as a fraction of the turned path's axis-aligned box; 1575 reads fractions on the shape's
own turned frame, so an old end would jump on first load. A port picked on a turned shape now carries `f` (frame), and an
anchor without it on a turned shape is read on the path's box, as it was stored. Run in node on a 200x100 rectangle turned
30 degrees about (400, 350), the same as tests/test_wb_rotated_frame_1575.py."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_wb_rotated_frame_1575 import _fn, _turn

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _run() -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    parts = [
        _fn("whiteboard-items-drag.js", "wbTransformPathD"),
        _fn("whiteboard-items-drag.js", "wbPathBBox"),
        _fn("whiteboard-connectors.js", "wbRotatePoint"),
        _fn("whiteboard-connectors.js", "wbBoxCenter"),
        _fn("whiteboard-groups.js", "wbSketchFrame"),
        _fn("whiteboard-groups.js", "wbItemFramedPorts"),
        _fn("whiteboard-groups.js", "wbAnchorBox"),
        _fn("whiteboard-connectors.js", "wbPortFractions"),
        _fn("whiteboard-connectors.js", "wbAnchorPositions"),
        _fn("whiteboard-connectors.js", "wbAnchorPoint"),
    ]
    script = (
        "const wbFrameCache = new Map(), wbPortCache = new Map(), wbFramedPortLists = new WeakMap(), wbFmtState = {};\n"
        "const WB_FIXED_ANCHORS = [{x:0,y:0},{x:0.5,y:0}], WB_FILLABLE_SHAPES = new Set();\n"
        "const wbPortsForPath = () => [{x:0,y:0},{x:0.5,y:0}];\n"
        "const wbItemRotation = () => 0;\n"
        "const wbSketchParsedData = (s) => JSON.parse(s.data);\n"
        "const wbItemBBox = (k, i) => wbPathBBox(JSON.parse(i.data).d);\n"
        + "\n".join(parts)
        + "\nwbItemBBox.frame = wbSketchFrame;\nwbItemBBox.framedPorts = wbItemFramedPorts;\nwbItemBBox.anchorBox = wbAnchorBox;\n"
        + "wbItemBBox.turned = (k, i) => { const f = wbSketchFrame(i); return f ? { box: f.box, rot: f.turned } : { box: wbItemBBox(k, i), rot: 0 }; };\n"
        + """
const d = "M300 300 L500 300 L500 400 L300 400 Z";
const turned = wbTransformPathD(d, { rotate: 30, anchorX: 400, anchorY: 350 });
const sk = { id: 1, data: JSON.stringify({ d: turned, turned: 30 }) };
const up = { id: 2, data: JSON.stringify({ d }) };
console.log(JSON.stringify({
  axis: wbPathBBox(turned),
  legacy: wbAnchorPoint("sketch", sk, { x: 0.5, y: 0 }),
  framed: wbAnchorPoint("sketch", sk, { x: 0.5, y: 0, f: 1 }),
  ports: wbPortFractions("sketch", sk),
  uprightPorts: wbPortFractions("sketch", up),
  picked: wbAnchorPositions("sketch", sk)[1].anchor,
}));
"""
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_an_anchor_stored_before_the_frame_fix_keeps_its_end():
    out = _run()
    box = out["axis"]
    assert out["legacy"]["x"] == pytest.approx((box["minX"] + box["maxX"]) / 2, abs=0.01)
    assert out["legacy"]["y"] == pytest.approx(box["minY"], abs=0.01)


def test_a_port_picked_on_a_turned_shape_is_marked_and_read_on_its_frame():
    out = _run()
    assert all(p.get("f") == 1 for p in out["ports"]) and out["picked"].get("f") == 1
    assert all("f" not in p for p in out["uprightPorts"])
    px, py = _turn(400, 300)
    assert out["framed"]["x"] == pytest.approx(px, abs=0.01) and out["framed"]["y"] == pytest.approx(py, abs=0.01)


def test_edge_anchors_and_group_outlines_use_the_turned_frame():
    groups = (JS / "whiteboard-groups.js").read_text(encoding="utf-8")
    edge = groups[groups.index("wbItemBBox.edgeAnchor ="):]
    edge = edge[: edge.index("\n  };")]
    assert "wbItemBBox.turned(kind, item)" in edge and "f: 1" in edge
    handles = (JS / "whiteboard-handles.js").read_text(encoding="utf-8")
    draw = handles[handles.index("function wbDrawSketchHandles("):]
    assert "const frame = wbItemBBox.frame(sketch)" in draw[:2000]
    # A group turn composes its angle with the member's own frame turn, and a cancel puts the frame turn back.
    assert "`${spin} ${outline.dataset.turn" in handles
    assert "wbTurnMultiOutline(row.entry.item.id, `rotate(${angle} ${centerX} ${centerY})`)" in handles
