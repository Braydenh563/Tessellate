"""The corner rig draws every frame when its next half-rate step would be big (L-world-class-925).

At 30 a second the corner companion's rig decided to draw every frame from the shoulder's speed
after a step; a shoulder speeding up from rest crossed that speed inside one 33ms step, so the
step was two frames' worth: 4.7 to 6.1 degrees in a 60fps frame (atlas669-clicks.js acts-float-f/m,
limit 4). The frame loop here is the rig's gate as written (skip a frame under `gapMs` unless
`fast`), run in node on the real spring and `stepBig`."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

MOTION = frontend_text("atlas-motion.js")


def _src(name: str) -> str:
    m = re.search(rf"const {name} = [^;\n]*;|function {name}\(.*?\n\}}\n", MOTION, re.S)
    assert m, f"{name} moved"
    return m.group(0) + "\n"


def _run(cases):
    parts = [_src(n) for n in ("ATLAS_RIG_MAX_SPEED", "ATLAS_RIG_RAMP", "atlasRigSpring")]
    big = re.search(r"atlasRigFrame\.stepBig = .*?\n\};\n", MOTION, re.S)
    half = re.search(r"atlasRigFrame\.halfStep = .*?\n\};\n", MOTION, re.S)
    assert big and half, "stepBig or halfStep moved"
    loop = """
const atlasRigFrame = {};

atlasRigFrame.gapMs = %s;
atlasRigFrame.fastDeg = %s;
%s
const run = ([from, to, ms, drift = 0]) => {
  const j = { x: from, v: 0, t: null, w: 10 };
  atlasRigSpring(j, from, 1 / 60, 0.8);
  let at = 0, fast = false, drawn = from, worst = 0, draws = 0;
  for (let f = 1; f <= ms / (1000 / 60); f += 1) {
    const now = f * (1000 / 60);
    if (at && now - at < atlasRigFrame.gapMs && !fast) continue;
    const dt = at ? Math.min(0.05, (now - at) / 1000) : 1 / 60;
    const was = j.x;
    // A drifting target (a probe's animation): it moves on by `drift` degrees a second.
    atlasRigSpring(j, to + drift * (now / 1000), dt, 0.8);
    at = now;
    fast = atlasRigFrame.stepBig(j, 0.8) || !!atlasRigFrame.halfStep(j, was, dt);
    worst = Math.max(worst, Math.abs(j.x - drawn));
    drawn = j.x;
    draws += 1;
  }
  return [+worst.toFixed(2), draws, +Math.abs(j.x - to).toFixed(2)];
};
console.log(JSON.stringify(%s.map(run)));
""" % (
        re.search(r"atlasRigFrame\.gapMs = (\d+);", MOTION).group(1),
        re.search(r"atlasRigFrame\.fastDeg = ([\d.]+);", MOTION).group(1),
        big.group(0) + half.group(0),
        json.dumps(cases),
    )
    src = "".join(parts) + loop
    return json.loads(subprocess.run(["node", "-e", src], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the spring")
def test_no_drawn_step_of_the_corner_rig_is_over_the_frame_limit():
    raise_, mid, lower, nudge, drift = _run([[0, -120, 1500], [0, -35, 1000], [-60, 10, 1500], [0, 4, 800], [0, 8, 1500, 150]])
    assert drift[0] <= 3.4, drift  # a target that keeps moving at 150 a second
    for worst, _draws, left in (raise_, mid, lower):
        assert worst <= 3.4, worst  # 4.7 to 6.1 before (acts-float-f/m), limit 4
        assert left < 0.5, left  # and it still arrives
    # Not made stiff: a big raise still cruises at the cap's 200 a second (3.3 a frame).
    assert raise_[0] >= 3.2, raise_
    # A nudge keeps the half rate: well under one draw a frame (48 frames).
    assert nudge[0] <= 3.4 and nudge[1] <= 30, nudge

