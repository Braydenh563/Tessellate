"""Source text: the camera and drawn names need a canvas, the pure maths runs under node, the numbers are in the CHANGELOG. Tessellation's cells fill the free width, so the box needs no shift (L-graph-1501, and the owner's look request of 2026-12-24)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
ZERO = {"top": 0, "bottom": 0, "left": 0, "right": 0}


def _width(width: int, height: int, ins: dict) -> float:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    src = (JS / "graph-canvas-frame.js").read_text(encoding="utf-8")
    body = "function gcTreemapWidth(" + src.split("function gcTreemapWidth(", 1)[1].split("\n  }\n", 1)[0] + "\n}"
    script = f"{body}\nconsole.log(JSON.stringify(gcTreemapWidth({width}, {height}, {json.dumps(ins)})));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def _fits(got: float, width: int, height: int, ins: dict) -> bool:
    k = (height - ins["top"] - ins["bottom"] - 20) / height  # the scale the fit draws the box at
    return got * k == pytest.approx(width - ins["left"] - ins["right"] - 20)


def test_the_box_fills_the_free_width_at_the_scale_its_height_sets():
    for ins in (ZERO, {**ZERO, "top": 58, "bottom": 89}, {**ZERO, "top": 58, "right": 300}):
        assert _fits(_width(1262, 701, ins), 1262, 701, ins)


def test_the_minimap_corner_takes_no_part():
    """Changed 2026-12-24 (was: cut on both sides for the corner): a box fitted whole hides the minimap."""
    ins = {**ZERO, "top": 58, "bottom": 89, "corner": {"left": 4, "right": 190, "top": 58, "bottom": 194}}
    assert _fits(_width(1262, 701, ins), 1262, 701, ins)


def test_no_room_to_measure_keeps_the_width():
    assert _width(1262, 100, {**ZERO, "top": 90}) == 1262


def test_the_layout_gets_that_width_and_the_frame_the_full_one():
    text = (JS / "graph-canvas-render.js").read_text(encoding="utf-8")
    assert "GC.gcTreemapWidth(width, height" in text
    assert "s.layoutKind, ...room, gcTess" in text  # the tree gets its fit's own room the same way (2026-12-22)
    assert "frameTree(s.svg, s.zoom, gcTreeFrameNodes(s.tree, nodes), width, height" in text
