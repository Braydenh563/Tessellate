"""Source text: the camera and drawn names need a canvas, the pure maths runs under node, the numbers are in the CHANGELOG. An arc that meets the minimap's corner clears it by squashing its rise, not by giving up a side (L-graph-1500)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ZERO = {"top": 0, "bottom": 0, "left": 0, "right": 0}
JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _pane() -> str:
    return (JS / "graph-canvas-pane.js").read_text(encoding="utf-8")


def _clear(corner: dict, w: int, h: int, vertical: bool, ins: dict | None = None) -> dict:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    src = _pane()
    body = "function gcArcClear(" + src.split("function gcArcClear(", 1)[1].split("\n  }\n", 1)[0] + "\n}"
    script = f"{body}\nconsole.log(JSON.stringify(gcArcClear({json.dumps(corner)}, {w}, {h}, {json.dumps(vertical)}, {json.dumps(ins or ZERO)})));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_a_top_corner_costs_the_row_equal_room_above_and_below():
    got = _clear({"left": 0, "right": 200, "top": 0, "bottom": 150}, 1280, 700, False)
    assert got == {"top": 150, "bottom": 150, "left": 0, "right": 0}


def test_the_room_is_added_past_the_inset_on_both_sides_so_the_free_centre_holds():
    ins = {"top": 58, "bottom": 89, "left": 0, "right": 0}
    got = _clear({"left": 4, "right": 190, "top": 58, "bottom": 194}, 1280, 800, False, ins)
    assert got == {"top": 194, "bottom": 225, "left": 0, "right": 0}
    assert (got["top"] + 800 - got["bottom"]) / 2 == (ins["top"] + 800 - ins["bottom"]) / 2


def test_a_bottom_corner_is_measured_from_the_bottom_edge():
    got = _clear({"left": 0, "right": 200, "top": 600, "bottom": 700}, 1280, 700, False)
    assert got == {"top": 100, "bottom": 100, "left": 0, "right": 0}


def test_a_vertical_arc_clears_across_the_width():
    got = _clear({"left": 1000, "right": 1280, "top": 0, "bottom": 150}, 1280, 700, True)
    assert got == {"top": 0, "bottom": 0, "left": 280, "right": 280}


def test_the_arc_frame_tries_the_clear_before_the_band():
    body = _pane().split("function gcFrameArc(", 1)[1].split("\n  }\n", 1)[0]
    assert body.index("gcArcClear(") < body.index("gcFitInsets(gcTab, true)")
