"""Source text: the tick function lives in a classic script's shared scope, so the test runs its text in a node vm; no browser or real clock is involved.

L-ui-modernisation-217 (owner 2026-11-29, option b): the dress morph's tick is 200 ms once the figure has been
quiet, and 100 ms while it is active.

Idle `companion_idle_cpu` read about 135 ms/s against a cap of 120; about 90 of it is the morph's script and restyles
(17 timer fires, 26 to 33 style recalcs a second). Quiet means no input and no state change for `settle` ms. The
read is pure (`tickFor`), so a fixed clock decides it: no real time here.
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
LIFE = raw_whole(ROOT / "frontend" / "js" / "atlas-life.js")
NODE = shutil.which("node")


def _tick(idle_ms: float, state_ms: float) -> int:
    obj = re.search(r"^  atlasRigLower\.morph = \{.*?^  \};", LIFE, re.S | re.M)
    fn = re.search(r"^  atlasRigLower\.morph\.tickFor = .*?;$", LIFE, re.S | re.M)
    assert obj and fn, "the morph's tick rule is gone from atlas-life.js"
    script = f"const atlasRigLower = {{}};\n{obj.group(0)}\n{fn.group(0)}\nconsole.log(JSON.stringify(atlasRigLower.morph.tickFor({idle_ms}, {state_ms})));"
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_tick_is_100_while_active_and_200_once_quiet():
    assert _tick(0, 1e9) == 100
    assert _tick(5999, 1e9) == 100
    assert _tick(6001, 1e9) == 200
    assert _tick(1e9, 1e9) == 200


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_a_state_change_or_input_returns_it_to_100():
    assert _tick(1e9, 100) == 100
    assert _tick(100, 1e9) == 100
    assert _tick(1e9, 6001) == 200


def test_the_timer_uses_it_and_input_wakes_a_slow_tick():
    assert "M.tickFor(now - atlasTailCalm.rest.at" in LIFE
    assert "m.slow" in LIFE
