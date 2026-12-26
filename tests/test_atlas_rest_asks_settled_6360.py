"""Atlas going to rest or waking asks the page which animations run only once a frame has been drawn (L-general-6360).

`getAnimations` and an animation's own `playState` settle the page's style first, so asked in the task that changed the page
(a dialog closed, a window restored) the companion's step paid for the whole page: 78 to 261 ms at 4x CPU. The morph's step
and waker are run in node over the real files, with frames and timers by hand."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import unwrapped_copy

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const timers = new Map(), frames = [], log = [];
let ids = 0;
const drain = (list) => { const all = [...list.values()]; Array.isArray(list) ? list.splice(0) : list.clear(); for (const f of all) f(1); };
const ctx = { console, Math, Map, Set, Object, Array, Number, Float32Array, Promise, window: {},
  document: { hidden: false, documentElement: { hasAttribute: () => false }, body: { classList: { contains: () => false } } },
  performance: { now: () => 5000 }, setTimeout: (f) => (timers.set(++ids, f), ids), clearTimeout: (id) => timers.delete(id),
  atlasMotionOK: () => true, atlasBlink: { typing: () => false, saccade: { pace() {} } }, atlasFix: (v) => v,
  atlasRigWake: { afterPaint: (f) => frames.push(f) } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\n;this.__L = atlasRigLower; this.__C = atlasTailCalm;", ctx);
const M = ctx.__L.morph, C = ctx.__C;
const loop = { playState: "running", animationName: "atl-idle-sway", effect: { getComputedTiming: () => ({ iterations: Infinity }) },
  pause() { this.playState = "paused"; }, play() { this.playState = "running"; } };
const host = { className: "", hasAttribute: () => false, getAnimations: () => (log.push("ask"), [loop]) };
const box = { isConnected: true, classList: { contains: () => false }, closest: (s) => (s === "#nm-buddy, #desk-pet" ? host : null) };
let resting = false;
C.resting = () => resting;
C.flat = null;
C.rest.pacer = () => log.push("pacer");
M.build = () => []; M.scale = () => 1; M.pass = () => log.push("pass");
const rig = { box, lower: { state: "rest" } };
M.run(rig, host);
const out = {};
const take = () => log.splice(0);
drain(timers); out.live = take();
resting = true;
drain(timers); out.stepIntoRest = take(); out.waiting = frames.length;
drain(frames); out.afterTheFrame = take(); out.loop = loop.playState;
drain(timers); out.restingTurn = take(); out.noFrameAsked = frames.length === 0;
resting = false;
C.rest.stir(); C.rest.stir(); out.wake = take(); out.wakeState = loop.playState; out.wakeFrames = frames.length;
drain(frames); out.woken = take(); out.awake = loop.playState;
out.turnsLeft = timers.size;
console.log(JSON.stringify(out));
"""


def test_the_rest_is_asked_for_after_a_drawn_frame_and_never_in_the_changing_task() -> None:
    res = subprocess.run(["node", "-e", SCRIPT, str(unwrapped_copy(ROOT / "frontend" / "js" / "atlas-life.js"))], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["live"] == ["pass"]
    assert out["stepIntoRest"] == [] and out["waiting"] == 1, "the step waits for the frame"
    assert out["afterTheFrame"] == ["ask"] and out["loop"] == "paused"
    assert out["restingTurn"] == [] and out["noFrameAsked"], "a resting turn has nothing to ask"
    assert out["wake"] == [] and out["wakeState"] == "paused" and out["wakeFrames"] == 1, "two wakes in a task are one"
    assert out["woken"] == ["pacer", "pass"] and out["awake"] == "running"
    assert out["turnsLeft"] == 1, "one loop goes on"
