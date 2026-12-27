"""A phone's keyboard borrows the map's view; the map comes back down when it goes.

Tester, 2026-12-26, at 390 on touch: adding topics slid the map up into the space
above the keyboard, and it stayed there afterwards, its top off the screen over
an empty lower half. `wbRefitIfFitted` runs in node here against a stand-in
canvas: short while the keys are up, tall again after.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _moves(is_map: bool, ty: float, bottom: float) -> list:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = frontend_text("whiteboard-groups.js")
    start = source.index("function wbRefitIfFitted(")
    body = source[start : source.index("\n}\n", start) + 3]
    script = (
        "const moves = [], canvas = { clientWidth: 390, clientHeight: 364, offsetParent: {} };\n"
        "const wbInstances = { container: () => canvas }, wbFit = { on: false };\n"
        "const document = { querySelector: () => null };\n"
        f"const wbIsMap = () => {json.dumps(is_map)};\n"
        f"const wbContentBounds = () => ({{ minY: 0, maxY: {bottom} }});\n"
        "const wbFreeArea = () => ({ top: 60, bottom: canvas.clientHeight });\n"
        "const wbZoom = { translateBy: 'by' }, wbZoomToFit = () => moves.push('fit');\n"
        "const chain = { transition: () => chain, duration: () => chain, call: (f, x, y) => moves.push(Math.round(y)) };\n"
        f"const d3 = {{ zoomTransform: () => ({{ y: {ty}, k: 1 }}), select: () => chain }};\n"
        + body
        + "wbRefitIfFitted(); canvas.clientHeight = 721; wbRefitIfFitted(); wbRefitIfFitted(); console.log(JSON.stringify(moves));"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_a_map_off_the_top_comes_down_once_the_canvas_grows_back():
    # Top at -40 with 370px of room under it: down to 24px inside the free area, once.
    assert _moves(True, -40, 367) == [124]


def test_it_comes_down_no_further_than_the_room_below_it():
    assert _moves(True, -40, 700) == [37]


def test_a_map_that_fills_the_canvas_and_a_board_are_left_alone():
    assert _moves(True, -40, 900) == []
    assert _moves(False, -40, 367) == []
