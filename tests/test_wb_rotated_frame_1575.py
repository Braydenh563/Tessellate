"""Source text: the frame code is cut out of the files and run in node, because a browser is not here. L-whiteboard-1575, the owner: "if I rotate an object, the borders and anchor points and stuff dont rotate with it".

A shape's turn is baked into its path, so its selection frame, grips and ports were read off the path's axis-aligned box.
The frame code (`wbSketchFrame`, `wbAnchorPositions`, `wbAnchorPoint`) is cut out of the files and run in node on a 200x100
rectangle turned 30 degrees about (400, 350): the corners and ports must sit where that turn puts them."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _fn(file: str, name: str) -> str:
    text = (JS / file).read_text(encoding="utf-8")
    start = text.index(f"function {name}(")
    start = text.rindex("\n", 0, start) + 1
    end = text.index("\n  }\n", start) + 5
    return text[start:end]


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
        _fn("whiteboard-connectors.js", "wbAnchorPositions"),
        _fn("whiteboard-connectors.js", "wbAnchorPoint"),
    ]
    script = (
        "const wbFrameCache = new Map(), wbFramedPortLists = new WeakMap();\n"
        "const wbItemBBox = {}, wbItemRotation = () => 0;\n"
        "const wbPortFractions = () => [{x:0,y:0},{x:1,y:0},{x:1,y:1},{x:0,y:1},{x:0.5,y:0}];\n"
        "const wbSketchParsedData = (s) => JSON.parse(s.data);\n"
        + "\n".join(parts)
        + "\nwbItemBBox.frame = wbSketchFrame;\nwbItemBBox.framedPorts = wbItemFramedPorts;\nwbItemBBox.anchorBox = wbAnchorBox;\nwbItemBBox.turned = (k, i) => { const f = wbSketchFrame(i); return { box: f.box, rot: f.turned }; };\n"
        + """
const d = "M300 300 L500 300 L500 400 L300 400 Z";
const turned = wbTransformPathD(d, { rotate: 30, anchorX: 400, anchorY: 350 });
const sk = { id: 1, data: JSON.stringify({ d: turned, turned: 30 }) };
const f = wbSketchFrame(sk);
console.log(JSON.stringify({
  centre: f.centre, local: f.local, box: f.box,
  ports: wbAnchorPositions("sketch", sk).map((p) => [p.x, p.y]),
  point: wbAnchorPoint("sketch", sk, { x: 0.5, y: 0, f: 1 }),  // marked as a frame port (L-whiteboard-1576)
  upright: wbSketchFrame({ id: 2, data: JSON.stringify({ d }) }),
}));
"""
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _turn(x: float, y: float) -> tuple[float, float]:
    r = math.radians(30)
    dx, dy = x - 400, y - 350
    return 400 + dx * math.cos(r) - dy * math.sin(r), 350 + dx * math.sin(r) + dy * math.cos(r)


def test_a_turned_shape_frame_is_its_upright_box_turned_about_its_centre():
    out = _run()
    assert out["centre"]["x"] == pytest.approx(400, abs=0.01)
    assert out["centre"]["y"] == pytest.approx(350, abs=0.01)
    assert out["local"]["maxX"] - out["local"]["minX"] == pytest.approx(200, abs=0.01)
    assert out["local"]["maxY"] - out["local"]["minY"] == pytest.approx(100, abs=0.01)


def test_ports_sit_on_the_turned_corners_not_the_axis_aligned_box():
    out = _run()
    for (x, y), want in zip(out["ports"], [(300, 300), (500, 300), (500, 400), (300, 400), (400, 300)]):
        wx, wy = _turn(*want)
        assert x == pytest.approx(wx, abs=0.01) and y == pytest.approx(wy, abs=0.01)
    px, py = _turn(400, 300)
    assert out["point"]["x"] == pytest.approx(px, abs=0.01) and out["point"]["y"] == pytest.approx(py, abs=0.01)


def test_an_upright_shape_has_no_frame():
    assert _run()["upright"] is None
