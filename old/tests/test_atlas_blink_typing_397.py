"""L-ui-modernisation-397: no blink while a key is going down. A keypress in the Ask box took 328ms at 4x, 204 of it one
style recalc that the blink's `getComputedStyle` read paid for early. The real `atlasBlinkTick` runs in node with a fixed clock."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "frontend/js/atlas-motion.js"

SCRIPT = r"""
const src = require("fs").readFileSync(process.argv[1], "utf8");
const a = src.indexOf("const ATLAS_BLINK_TYPING_MS");
const b = src.indexOf("atlasState.blinkTimer = setTimeout(atlasBlinkTick, 3400", a);
const end = src.indexOf("}\n", b) + 2;
const body = src.slice(a, end);
let now = 1_000_000, queried = 0, timers = [];
const ctx = {
  Date: { now: () => now }, document: { querySelectorAll: () => (queried++, []), body: { classList: { contains: () => false } } },
  nmb: { keyAt: Number(process.argv[2]) },
  atlasState: { blinkTimer: 0 }, setTimeout: (fn, ms) => (timers.push(ms), 7), Math, performance: { now: () => 0 },
  atlasBlinkMay: () => false, atlasBlink: Object.assign(() => {}, { vitals: () => ({ gap: 1 }) }),
};
new Function(...Object.keys(ctx), body + "\natlasBlinkTick(); return 0;")(...Object.values(ctx));
console.log(JSON.stringify({ queried, timers }));
"""


def _run(key_at: int) -> dict:
    out = subprocess.run(["node", "-e", SCRIPT, str(PATH), str(key_at)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(shutil.which("node") is None, reason="node missing")
def test_a_tick_during_typing_reads_nothing_and_comes_back_later():
    got = _run(1_000_000 - 100)
    assert got["queried"] == 0
    # L-general-1103: it waits once for the quiet to end (2500 ms after the key, 100 ms ago, plus 16), not every 600 ms.
    assert got["timers"] == [2416]


@pytest.mark.skipif(shutil.which("node") is None, reason="node missing")
def test_a_tick_after_typing_blinks_as_before():
    got = _run(1_000_000 - 5000)
    assert got["queried"] == 1
