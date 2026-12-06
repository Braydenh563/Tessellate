"""Source text: the arm and hair layer order is how `atlas.js` draws the SVG; paint order is a drawing fact no unit can run without a browser, so the text pins the order a sweep measured.

L461: the feminine Atlas's right arm was drawn behind her hair.

The hair is its own layer, placed inside the body's breathing box before the
body drawing (which holds both arms), so every arm paints over the hair; and
the right arm now hangs beside the hip (INBOX 567, 568) instead of reaching out
across the hair to sow. These pin both, so a reorder cannot put it back.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATLAS = (ROOT / "frontend/js/atlas.js").read_text(encoding="utf-8")
LOOKS = (ROOT / "frontend/js/atlas-looks.js").read_text(encoding="utf-8")


def test_hair_layer_is_built_before_the_body_layer():
    names = ATLAS[ATLAS.index("const names = ["):]
    names = names[: names.index("];")]
    assert names.index('"hair"') < names.index('"body"')


def test_hair_goes_into_the_breathing_box_ahead_of_the_body_drawing():
    body = ATLAS[ATLAS.index('if (name === "body") {'):]
    assert body.index("into.appendChild(hairBox)") < body.index("into.appendChild(loopBox(name, svg))")


def test_the_right_arm_hangs_below_the_shoulder():
    arm = re.search(r"^\s*arm: \[\[([^\]]+)\], \[([^\]]+)\]\]", LOOKS, re.M)
    assert arm, "the right arm's segments"
    pts = [float(v) for v in (arm.group(1) + "," + arm.group(2)).split(",")]
    xs, ys = pts[0::2], pts[1::2]
    assert ys == sorted(ys), "it runs downward, shoulder to hand"
    assert max(xs) - min(xs) < 4, "it hangs, it is not held out"
