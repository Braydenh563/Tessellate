"""L-ui-modernisation-389: under the lite set the morph step still tells the rest whether it holds.

The blink, the irises' saccade, the mood drift and the tempo timers all stop when `atlasTailCalm.rest.on` is true,
and only the morph's step sets it. The step skipped `sync` while `data-atlas-lite` was on, so a figure woken before
lite engaged kept `on` false for the rest of the visit: under "Motion at rest: still" those timers ran at rest.
The step's text runs in a node vm with a fake clock and fake globals; no browser, no real clock.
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


def _run(lite: bool) -> list:
    run = re.search(r"^  atlasRigLower\.morph\.run = .*?^  \};", MORPH, re.S | re.M)
    assert run, "the morph's run function is gone from atlas-morph.js"
    script = f"""
const calls = [];
const timers = [];
globalThis.setTimeout = (fn) => (timers.push(fn), timers.length);
globalThis.clearTimeout = () => {{}};
const attrs = new Set({json.dumps(["data-atlas-lite"] if lite else [])});
globalThis.document = {{ hidden: false, documentElement: {{ hasAttribute: (a) => attrs.has(a) }}, body: {{ classList: {{ contains: () => false }} }} }};
globalThis.performance = {{ now: () => 1000 }};
globalThis.atlasMotionOK = () => true;
globalThis.atlasTailFrame = {{ covered: () => false }};
globalThis.atlasBlink = {{ saccade: {{ pace: () => {{}} }}, typing: () => false }};
globalThis.atlasTailCalm = {{
  rest: {{ at: 0, wake: new Set(), asks: () => false, sync: (box, state) => (calls.push(state), true) }}, scroll: {{ on: false }} }};
const atlasRigLower = {{ morph: {{ tick: 100 }} }};
{run.group(0)}
const box = {{ isConnected: true, classList: {{ contains: () => false }}, closest: () => null }};
atlasRigLower.morph.run({{ box, lower: {{ state: "idle" }} }}, {{}});
timers.shift()();
console.log(JSON.stringify(calls));
"""
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_lite_step_still_syncs_the_rest():
    assert _run(lite=True) == ["idle"]


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_full_step_syncs_once_as_before():
    assert _run(lite=False) == ["idle"]
