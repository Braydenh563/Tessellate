"""A glad tail's wag rests on the compositor (L-world-class-1560, L-world-class-1034).

atlasmoodfx.js (3 runs) measured delighted at 60 to 135 paints and 30 to 54 layouts a second, proud at 58 to 61 and
29 to 31: their lower-body states (`flutter`, `happy`, `hem_kick`) were not calm, so `atlasTailFrame` path-drew the
wag at 30 Hz the whole time the mood lasted, rest or not. The decision taken (the row's recommendation): keep the wag
and sway it on the compositor as `atlasTailRest` does a calm sway, at the wag's own quick beat and the arc its tip
draws (about 11 degrees a beat, peak to peak, at the table's swing; a whole-tail turn of the generic 0.6 share would
be twice that).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import nmb_curve_js, unwrapped_whole

LIFE = unwrapped_whole(Path(__file__).resolve().parents[1] / "frontend" / "js" / "atlas-life.js")


def _fn(name: str) -> str:
    start = LIFE.index(f"function {name}(")
    depth = 0
    for i in range(LIFE.index(") {", start) + 2, len(LIFE)):
        depth += LIFE[i] == "{"
        depth -= LIFE[i] == "}"
        if depth == 0:
            return LIFE[start : i + 1]
    raise AssertionError(name)


def test_the_glad_states_rest_like_the_calm_ones() -> None:
    calm = re.search(r"atlasTailCalm\.states = new Set\(\[([^\]]*)\]\)", LIFE).group(1)
    states = set(re.findall(r'"(\w+)"', calm))
    assert {"flutter", "happy", "hem_kick"} <= states
    # Their tails are the wag (and, glad, a flick or a figure of eight).
    assert re.search(r'flutter: \[\["wag", 1\]\]', LIFE)


def test_reduced_motion_still_holds_the_tail_still() -> None:
    frame = _fn("atlasTailFrame")
    # The rest's sway is only started live; `live` asks the motion gate first.
    assert "const live = atlasMotionOK(box)" in frame
    assert "if (live && tail.calm && now >= tail.settle) {" in frame


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_wag_sways_at_its_own_beat_and_arc() -> None:
    src = nmb_curve_js() + "const atlasFix = (v) => +v.toFixed(2);\n" + _fn("atlasTailRest")
    script = r"""
const vm = require("vm");
const ctx = {};
vm.createContext(ctx);
vm.runInContext(process.argv[1], ctx);
const run = (act, p) => {
  const made = [];
  const svg = { style: {}, viewBox: { baseVal: { x: 0, y: 0, width: 100, height: 100 } }, animate: (keys, opts) => (made.push({ keys, opts }), {}) };
  ctx.atlasTailRest({ box: { dataset: {} }, svg, rest: [[50, 50]], act }, p);
  return { deg: Number(/rotate\(([\d.]+)deg\)/.exec(made[0].keys[1].transform)[1]), ms: made[0].opts.duration };
};
process.stdout.write(JSON.stringify({ wag: run("wag", { amp: 0.46, period: 0.66 }), sway: run("sway", { amp: 0.4, period: 3 }), slow: run("curl", { amp: 0.19, period: 1.2 }) }));
"""
    out = subprocess.run(["node", "-e", script, src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # The wag keeps its quick beat (no 2.4 s floor) and its tip's arc: 10.9 degrees a beat peak to peak, measured from
    # `atlasTailShape` on the drawn rest shape at the table's swing, so about 5.3 a side.
    assert got["wag"]["ms"] == 660
    assert 4.5 <= got["wag"]["deg"] <= 6
    # Every other act is as it was: a slow sway of the generic share, never under 2.4 s.
    assert got["sway"] == {"deg": 10, "ms": 3000}
    assert got["slow"]["ms"] == 2400
