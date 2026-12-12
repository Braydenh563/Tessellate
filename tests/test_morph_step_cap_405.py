"""L-ui-modernisation-405: the first live morph step after a pause draws a bounded number of paths.

A cover lifting (Settings closing) leaves every target undrawn (`dc` null, due Infinity), so the first step drew all of
them: 37 paths, 5 to 15 ms at 4x CPU in a Playwright run, and 128 ms in the owner's trace with the page's own work beside
it. `pass` now draws at most `maxDraw` per step, the most overdue first; the rest stay due and go on the next ticks.
Run in a node vm with fake targets; no browser, no clock.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import raw_whole

ROOT = Path(__file__).resolve().parents[1]
MORPH = raw_whole(ROOT / "frontend" / "js" / "atlas-morph.js")
NODE = shutil.which("node")
BUDGET_MS = 16
# Measured at 4x CPU (probe: scratchpad, 37 targets): 11.5 ms for 37 draws, so a step of 12 is about 4 ms.
MAX_DRAW = 12


def _grab(name: str) -> str:
    found = re.search(rf"^  atlasRigLower\.morph\.{name} = .*?^  \}};?$", MORPH, re.S | re.M)
    assert found, f"{name} is gone from atlas-morph.js"
    return found.group(0)


def test_the_cap_is_set_and_small() -> None:
    cap = re.search(r"maxDraw: (\d+),", MORPH)
    assert cap, "morph.maxDraw is gone"
    assert 1 <= int(cap.group(1)) <= MAX_DRAW, "the per-step draw cap was raised"
    assert BUDGET_MS > 0


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_a_pass_after_a_pause_draws_at_most_the_cap_and_finishes_in_a_few_ticks() -> None:
    script = f"""
const atlasRigLower = {{ morph: {{ px: 0.5, slope: 1, maxDraw: {MAX_DRAW} }} }};
{_grab("due")}
{_grab("pass")}
const M = atlasRigLower.morph;
let drawn = [];
M.draw = (t) => drawn.push(t.id);
const targets = Array.from({{ length: 37 }}, (_, i) => ({{ id: i, dc: null, dg: 0, reach: 1 }}));
const m = {{ targets, clock: 5, gain: 1, ang: [] }};
const counts = [];
for (let tick = 0; tick < 5; tick += 1) {{
  drawn = [];
  m.clock += 0.001;
  counts.push(M.pass(m, 0.5));
  if (drawn.length !== counts[tick]) throw new Error("count disagrees with draws");
}}
console.log(JSON.stringify({{ counts, all: targets.every((t) => t.dc !== null) }}));
"""
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    got = json.loads(out.stdout)
    assert max(got["counts"]) <= MAX_DRAW, got
    assert got["counts"][0] == MAX_DRAW, got
    assert got["all"], "a target was starved by the cap"
