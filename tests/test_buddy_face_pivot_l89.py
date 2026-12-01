"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

A face act's pivot never moves the face's transform-origin (L-general-89).

atlas669-clicks.js on a quiet machine: in the large view (`--nmb-scale` 2.2) a
poke, a rub or a tickle on a floating companion moved the whole figure 55px
in one frame. The face's `scale` turns about its transform-origin (50% 50%
floating, 5px hanging, `--nmb-edge` standing), and each act's keyframes set
the origin to their own pivot (50% 100%), so the scaled box jumped by
(2.2 - 1) x 46px when the act began and back when it ended. The pivot is now
written into the act's transform about the resting origin
(`nameMarkBuddyPivot`), so the origin, and with it the scale, never moves.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "avatars.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = SRC.index(f"function {name}(")
    return SRC[start : SRC.index("\n  }\n", start) + 4]


def test_no_face_act_sets_its_own_transform_origin():
    """Source text: the six acts run only inside a live companion with Web Animations;
    the behaviour of the helper they share is asserted in node below."""
    # Every `face.animate(` keyframe list that names a pivot goes through the helper.
    assert not re.search(r"transformOrigin: \"\d+% \d+%\"", SRC)
    # Six acts (rub, tickle, boop, pat, twirl, flip) and the definition.
    assert SRC.count("nameMarkBuddyPivot(face, ") >= 7


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_pivot_is_written_about_the_resting_origin():
    js = _fn("nameMarkBuddyPivot") + """
const face = (origin) => ({ offsetWidth: 64, offsetHeight: 92, origin });
globalThis.getComputedStyle = (f) => ({ transformOrigin: f.origin });
const frames = [{ transform: "rotate(0deg)" }, { transform: "rotate(-6deg)", offset: 0.25 }];
console.log(JSON.stringify({
  float: nameMarkBuddyPivot(face("32px 46px"), frames, "50% 100%"),
  stand: nameMarkBuddyPivot(face("32px 92px"), frames, "50% 100%"),
  hang: nameMarkBuddyPivot(face("32px 5px"), frames, "50% 60%"),
  odd: nameMarkBuddyPivot(face("auto"), frames, "50% 100%"),
}));
"""
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out["float"][1] == {"transform": "translate(0px, 46px) rotate(-6deg) translate(0px, -46px)", "offset": 0.25}
    assert all("transformOrigin" not in f for f in out["float"] + out["stand"] + out["hang"])
    # Standing, the resting origin is the pivot already: the frames are as written.
    assert out["stand"] == [{"transform": "rotate(0deg)"}, {"transform": "rotate(-6deg)", "offset": 0.25}]
    assert out["hang"][0]["transform"] == "translate(0px, 50.2px) rotate(0deg) translate(0px, -50.2px)"
    # An origin that cannot be read keeps the act's own pivot (the old way) rather than guess.
    assert out["odd"][0]["transformOrigin"] == "50% 100%"
