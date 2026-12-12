"""Source text: the morph's step is run in node over the real atlas-life.js (its hand-off is behaviour), but the calm
tail's side needs a live figure (rig, springs, DOM layers and frames) to reach its calm branch, so that half is read.

Atlas idle (#224): the calm tail's beat rides the morph's 100 ms tick, so the two loops share one main frame. Out of
phase they asked for about 26 main frames a second at idle, and each one restyles every ring and orbit loop
(composited animations still restyle once per main frame in Chrome). Numbers are in the CHANGELOG line."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import unwrapped_copy
from tests._js_scope import unwrapped_whole

ROOT = Path(__file__).resolve().parent.parent
LIFE = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-life.js")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const src = fs.readFileSync(process.argv[1], "utf8");
const timers = [];
const ctx = { console, Math, Map, Set, Object, Array, Number, Float32Array, Promise, window: {},
  document: { hidden: false, documentElement: { hasAttribute: () => false }, body: { classList: { contains: () => false } } },
  performance: { now: () => 5000 }, setTimeout: (f, ms) => (timers.push([f, ms]), timers.length), clearTimeout: () => {},
  atlasMotionOK: () => true, atlasBlink: { saccade: { pace() {} } }, atlasFix: (v) => v };
vm.createContext(ctx);
vm.runInContext(src + "\n;this.__L = atlasRigLower; this.__C = atlasTailCalm;", ctx);
const M = ctx.__L.morph, order = [];
ctx.__C.rest.sync = () => false;
M.build = () => [];
M.scale = () => 1;
M.pass = () => order.push("pass");
const box = { isConnected: true, classList: { contains: () => false }, closest: () => null };
box.atlasRide = () => order.push("tail");
M.run({ box, lower: { state: "rest" } }, null);
const [first] = timers.splice(0);
first[0]();
const out = { order: [...order], morphAt: box.atlasMorphAt, cleared: box.atlasRide === null, next: timers.map((t) => t[1]) };
first[0]();
out.again = order.slice(out.order.length);
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_live_morph_step_runs_the_waiting_tail_beat_first_and_once():
    res = subprocess.run(["node", "-e", SCRIPT, str(unwrapped_copy(ROOT / "frontend" / "js" / "atlas-life.js"))], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout.strip().splitlines()[-1])
    # The tail's reads come before the paths' writes, in the same task; then the hand-off is spent.
    assert out["order"] == ["tail", "pass"]
    assert out["morphAt"] == 5000 and out["cleared"] is True
    assert out["next"] == [100]
    # A step with no beat waiting draws the paths alone.
    assert out["again"] == ["pass"]


def test_the_calm_tail_hands_its_beat_to_a_live_morph_tick():
    i = LIFE.index("function atlasTailFrame(tail, now)")
    frame = LIFE[i : LIFE.index("const ATLAS_TAIL_CALM_MS", i)]
    assert "box.atlasRide =" in frame and "box.atlasMorphAt" in frame
    # The fallback stays a timer, so a morph that stops can never stall the tail.
    assert "clearTimeout(id)" in frame
