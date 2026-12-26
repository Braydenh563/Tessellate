"""Source text: the rail's CSS rule is read as text (a stylesheet has no node harness here); the free-area function runs in node.

L-whiteboard-1574: the free canvas a fit centres in. A short rail at the left edge is a left cut, never a band
across the top (measured at 1440x900: the 224 px rail pushed the free top to 282 and the fit sat low and small)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SCRIPT = """
const WB_FIT_OCCLUDERS = %(sel)s;
const boxes = %(boxes)s;
const container = { getBoundingClientRect: () => boxes.container };
const document = { querySelector: (s) => (boxes[s] ? { hidden: false, closest: () => null, getBoundingClientRect: () => boxes[s] } : null) };
const getComputedStyle = () => ({ display: "flex", visibility: "visible" });
%(fn)s
console.log(JSON.stringify(wbFreeArea(container)));
"""


def _free(boxes: dict) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = frontend_text("whiteboard-groups.js")
    fn = re.search(r"function wbFreeArea\(container\) \{.*?\n\}\n", src, re.S).group(0)
    sel = list(k for k in boxes if k != "container")
    full = {k: {"left": v[0], "top": v[1], "right": v[2], "bottom": v[3], "width": v[2] - v[0], "height": v[3] - v[1]}
            for k, v in boxes.items()}
    script = SCRIPT % {"sel": json.dumps(sel), "boxes": json.dumps(full), "fn": fn}
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


def test_short_left_rail_cuts_the_left_not_the_top():
    area = _free({"container": (4, 52, 1436, 855), "#wb-topbar": (12, 60, 1428, 102),
                  "#wb-tools-panel": (316, 803, 1124, 849), "#wb-sidebar": (12, 110, 54, 334)})
    assert area["top"] == 50 and area["bottom"] == 751
    assert area["left"] == 50 and area["right"] == 1432


def test_a_tall_panel_still_cuts_its_side():
    area = _free({"container": (0, 0, 1000, 800), "#wb-format": (760, 0, 1000, 800)})
    assert (area["left"], area["right"]) == (0, 760)


def test_collapsed_sidebar_hugs_its_icons():
    """L-whiteboard-1573: the 14rem floor is the open panel's; a closed rail ends with its last tab (measured 224 px
    before, the tabs' own height after)."""
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.wb-sidebar:has\(>\.hidden\) \{(.*?)\}", css, re.S).group(1)
    assert "bottom: auto" in rule and "min-height: 0" in rule
