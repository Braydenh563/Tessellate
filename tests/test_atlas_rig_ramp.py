"""Source text: `atlasRigSpring` lives in a classic script's shared scope, so the test runs its text in a node vm; the drawn arm is measured by companionblend.js.

A big rig move leaves rest on a ramp (companionblend.js, the stretch cut).

An arm held at 158 degrees went from still to the 200 a second cap inside one 4 ms step: 2px of the drawn arm in a
frame at the cut, against 0.7 while the act ran. A jump over 40 degrees now lifts the cap from the joint's own speed
to the maximum over `ATLAS_RIG_RAMP`; a joint already moving fast keeps its speed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
MOTION = unwrapped((ROOT / "frontend" / "js" / "atlas-motion.js").read_text(encoding="utf-8"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = r"""
const vm = require("vm");
const ctx = { Math, Number, Object };
vm.createContext(ctx);
vm.runInContext(process.argv[1] + "\n;globalThis.__spring = atlasRigSpring;", ctx);
const [x0, v0, target] = JSON.parse(process.argv[2]);
const j = { x: x0, v: v0, w: 14, t: x0 };
const speeds = [];
for (let f = 0; f < 60; f += 1) { ctx.__spring(j, target, 1 / 60, 0.9); speeds.push(Math.abs(j.v)); }
process.stdout.write(JSON.stringify(speeds));
"""


def _speeds(x0: float, v0: float, target: float) -> list[float]:
    run = subprocess.run(["node", "-e", SCRIPT, MOTION, json.dumps([x0, v0, target])], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@needs_node
def test_a_big_move_from_rest_ramps_up_and_still_reaches_the_cap() -> None:
    s = _speeds(158, 0, 0)
    assert s[0] < 20, "the first frame is a gentle start, not the 200 a second cap"
    assert s[9] < 140, "a sixth of a second in, still well under the cap"
    assert all(b - a < 25 for a, b in zip(s, s[1:])), "no frame adds more than 25 degrees a second"
    assert max(s) == pytest.approx(200, abs=0.01) and max(s) <= 200


@needs_node
def test_a_joint_already_fast_keeps_its_speed_on_a_big_jump() -> None:
    assert _speeds(60, -190, -60)[0] >= 150, "a swing in flight is not slowed to the ramp"


@needs_node
def test_a_small_move_is_unchanged_by_the_ramp() -> None:
    s = _speeds(0, 0, 30)
    assert max(s) < 200 and s[0] > 25, "a 30 degree move keeps its own spring"
