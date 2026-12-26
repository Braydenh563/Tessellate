"""L-general-8556: a figure redrawn while the companion rests. The rest keeps the loops it paused and the wakers of the
figures it parked; the gone ones kept their whole figure in memory (963 nodes and 32 listeners a screensaver start, with
the machine busy) and the new figure's loops ran on through the rest.

Runs the rest's own sync in node against stand-in figures (`tests/test_atlas_rest_asks_settled_6360.py` has the rig)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped_copy

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const ctx = { console, Math, Map, Set, Object, Array, Number, Float32Array, Promise, window: {},
  document: { hidden: false, documentElement: { hasAttribute: () => false }, body: { classList: { contains: () => false } } },
  performance: { now: () => 5000 }, setTimeout: () => 1, clearTimeout: () => {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\n;this.__C = atlasTailCalm;", ctx);
const C = ctx.__C;
C.resting = () => true;
C.flat = null;
const figure = () => {
  const target = { isConnected: true };
  return { playState: "running", animationName: "atl-idle-sway", effect: { target, getComputedTiming: () => ({ iterations: Infinity }) },
    pause() { this.playState = "paused"; }, play() { this.playState = "running"; } };
};
let loops = [figure()];
const host = { className: "", hasAttribute: () => false, getAnimations: () => loops };
const box = () => ({ isConnected: true, classList: { contains: () => false }, closest: (s) => (s === "#nm-buddy, #desk-pet" ? host : null) });
const first = box();
C.rest.sync(first, "rest");
const waker = Object.assign(() => {}, { box: first });
C.rest.wake.add(waker);
const out = { asksSettled: C.rest.asks(first, "rest") };
// Redrawn: the old figure leaves the page, a new one with its own running loops stands in.
const old = loops[0];
old.effect.target.isConnected = false;
first.isConnected = false;
loops = [figure()];
const second = box();
out.asksRedrawn = C.rest.asks(second, "rest");
C.rest.sync(second, "rest");
out.held = C.rest.held.map((a) => (a === old ? "old" : a === loops[0] ? "new" : "?"));
out.newLoop = loops[0].playState;
out.wakers = C.rest.wake.size;
console.log(JSON.stringify(out));
"""


def test_a_figure_redrawn_during_a_rest_is_let_go_and_the_new_one_held() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    res = subprocess.run([node, "-e", SCRIPT, str(unwrapped_copy(ROOT / "frontend" / "js" / "atlas-life.js"))], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["asksSettled"] is False, "a settled rest asks nothing"
    assert out["asksRedrawn"] is True, "a redrawn figure is asked about"
    assert out["held"] == ["new"] and out["newLoop"] == "paused"
    assert out["wakers"] == 0
