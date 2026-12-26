"""L-general-117: the face look counts a peeking figure by the same strip the chooser places it by.

`nameMarkBuddyShape` puts a peek (legs "peek", tucked behind the bottom bar) at the eyes strip, x 8 to 56 and
y 36 to 72 of its 64x92 box; the face look sampled the whole drawn box, through the click-transparent air above
the head. At 1440 on Chat a 0.75 peek whose box reached over the Ask/Agent pill passed the chooser's shape test and
failed the face test, so each such pick cost one extra step aside (measured with the drawn box at 1205,791 and a
control at y 801 to 831: shape clear, face count 2). The look runs here in node as written, over the real shape.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

PLACE = frontend_text("avatars-place.js")
SHAPE = frontend_text("avatars-shape.js")
VIEWS = frontend_text("avatars-views.js")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n}\n", start) + 2]


def _count(legs: str, scale: float, control: dict) -> int:
    """Controls found under a 64x92 face drawn at (1205, 791) at `scale`, with one control on the page."""
    script = "\n".join(
        [
            "const NMB_W = 64, NMB_H = 92, NMB_SEAT = 72, innerWidth = 1440, innerHeight = 900;",
            "const NAME_MARK_BUDDY_NEVER_COVER = 'x';",
            f"const c = {json.dumps(control)};",
            "const hit = { closest: () => ({ closest: () => null, getBoundingClientRect: () => c }) };",
            "const nmb = { scale: 1, underFigure: (px, py) => (px >= c.left && px < c.right && py >= c.top && py < c.bottom ? hit : null) };",
            "const nameMarkBuddyIndexReset = () => {};",
            _fn(SHAPE, "nameMarkBuddyShapeAt1").replace("document.querySelector(", "(() => null)("),
            _fn(PLACE, "nameMarkBuddyFaceControls"),
            f"const s = {scale}, w = 64 * s, h = 92 * s;",
            f"const buddy = {{ dataset: {{ legs: {json.dumps(legs)} }}, querySelector: () => ({{ getBoundingClientRect: () => ({{ left: 1205, top: 791, width: w, height: h }}) }}) }};",
            "console.log(JSON.stringify(nameMarkBuddyFaceControls(buddy).length));",
        ]
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _band(scale: float, top: float, bottom: float) -> dict:
    """A control across the drawn box, `top` to `bottom` px down the box at size 1."""
    return {"left": 1180, "top": 791 + top * scale, "right": 1300, "bottom": 791 + bottom * scale}


@needs_node
@pytest.mark.parametrize("scale", [1, 0.75])
def test_a_control_in_the_air_above_a_peeking_head_is_not_under_its_face(scale):
    assert _count("peek", scale, _band(scale, 0, 30)) == 0


@needs_node
@pytest.mark.parametrize("scale", [1, 0.75])
def test_a_control_over_the_eyes_strip_is_still_found(scale):
    assert _count("peek", scale, _band(scale, 40, 60)) > 0


@needs_node
def test_a_seated_face_is_still_counted_by_the_whole_box():
    assert _count("", 1, _band(1, 0, 30)) > 0


def test_the_chooser_path_counts_the_controls_the_look_found():
    body = _fn(VIEWS, "nameMarkBuddyNextSpot")
    # The list is named once (L-general-1786) so the kept tab pick is tested against the same controls.
    assert "const all = [...obstacles, ...extra];" in body
    assert "nameMarkBuddyChoose(tab, all, near)" in body and "nameMarkBuddyTabPick(tab, all)" in body
    assert body.index("const all") < body.index("if (!restored)")
