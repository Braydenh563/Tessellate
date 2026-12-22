"""Source text: the camera and drawn names need a canvas, the pure maths runs under node, the numbers are in the CHANGELOG. Tessellation's cells are sized to the width the minimap's corner leaves, so the box needs no shift (L-graph-1501)."""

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


def test_no_corner_keeps_the_width():
    assert _width(1262, 701, ZERO) == 1262


def test_a_corner_reaching_into_the_box_height_cuts_the_width_to_clear_it_on_both_sides():
    ins = {**ZERO, "top": 58, "bottom": 89, "corner": {"left": 4, "right": 190, "top": 58, "bottom": 194}}
    k = (701 - 58 - 89 - 20) / 701
    got = _width(1262, 701, ins)
    assert got * k == pytest.approx(1262 - 2 * 190)  # the box, centred, starts at the corner's far edge


def test_a_corner_below_the_box_leaves_the_width():
    ins = {**ZERO, "top": 0, "corner": {"left": 4, "right": 190, "top": 900, "bottom": 1000}}
    assert _width(1262, 701, ins) == 1262


def test_a_cut_past_half_is_not_made():
    ins = {**ZERO, "corner": {"left": 0, "right": 500, "top": 0, "bottom": 300}}
    assert _width(1262, 701, ins) == 1262


def test_the_layout_gets_the_cut_width_and_the_frame_the_full_one():
    text = (JS / "graph-canvas-render.js").read_text(encoding="utf-8")
    assert "GC.gcTreemapWidth(width, height" in text
    assert "s.layoutKind, ...room, gcTess" in text  # the tree gets its fit's own room the same way (2026-12-22)
    assert "frameTree(s.svg, s.zoom, gcTreeFrameNodes(s.tree, nodes), width, height" in text
