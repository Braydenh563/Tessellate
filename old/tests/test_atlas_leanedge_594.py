"""Source text: the act's look is measured in the running app (hand to sill 1 px at 4x), so
these pin the shapes and rules that produced it. L-general-594: lean-on-the-edge reads as
leaning on a wall.

Measured at 4x in the running app: the old T-post's crossbar sat 3 to 7 px under the
left hand and the raised right arm read as a wave; the redraw puts the sill 1 px under
the hand, props the chin with the free hand and hides the raised arm.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BODY = (ROOT / "frontend/js/atlas-body.js").read_text()
CSS = (ROOT / "frontend/css/atlas-lazy.css").read_text()


def test_ledge_is_a_wall_from_the_floor_with_a_sill():
    block = BODY[BODY.index('"nmp nmp-ledge"'):]
    block = block[: block.index("\n\n")]
    rects = re.findall(r'y: ([0-9.]+), width: ([0-9.]+), height: ([0-9.]+)', block)
    ys = {(float(y), float(h)) for y, _w, h in rects}
    assert any(y + h == 88 for y, h in ys), "the wall stands on the floor line (feet at y 88)"
    assert (52.0, 3.4) in ys, "the sill meets the resting left hand at y 52"


def test_leanedge_props_the_chin_and_drops_the_raised_arm():
    assert "#nm-buddy.nmb-act-leanedge .nm-atlas .atl-chin-hand { opacity: 1; }" in CSS
    assert "#nm-buddy.nmb-act-leanedge .atl-figure .nmb-arm-r { opacity: 0; }" in CSS
    assert "nmb-act-leanedge .atl-figure .nmb-arm-r { animation" not in CSS
