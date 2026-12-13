"""Source text: the arc fit runs in the browser on a measured canvas, which no unit route renders;
the helper it uses, `gcArcDensestCentre`, is run in node.

L-graph-85 (the owner, 2026-12-13: "the arc view doesnt fit properly again"): at Spread 100 on 41
notes the L770 floor (0.45) opened the arc with 24 of 41 dots in view at 1280x800 and both ends cut.
An arc whose whole fit is 0.25 or more is framed whole; below that (dots under 2px) it keeps the
readable floor, centred on its densest stretch rather than the middle of the line.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-layout.js").read_text(encoding="utf-8")
REGIONS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-canvas-regions.js").read_text(encoding="utf-8")
#: Lane AF moved the arc fit from `frameTree` into `arcFrame`, just above it.
BODY = JS[JS.index("function arcFrame(") : JS.index("function fillTracePickers")]


def test_an_arc_that_fits_at_a_quarter_is_framed_whole() -> None:
    assert "const ARC_WHOLE_FIT = 0.25;" in BODY
    #: Lane AF keeps the 0.25 rule beside L-graph-71's band (three quarters of a screen-step floor).
    assert "const lowest = fit >= Math.min(ARC_WHOLE_FIT, floor * 0.75) ? 0 : floor;" in BODY
    assert "const scale = Math.max(lowest, Math.min(1, fit));" in BODY


def test_a_floored_arc_is_centred_on_its_densest_stretch() -> None:
    assert "GraphCanvasKit.gcArcDensestCentre(" in BODY


HELPER_RUN = r"""
const vm = require("vm");
const sb = {};
vm.createContext(sb);
vm.runInContext(process.argv[1], sb);
const out = [];
// 30 notes packed at 0..290, five strays out to 2000: a 600-unit window sits on the pack.
const pack = [...Array(30).keys()].map((i) => i * 10).concat([800, 1100, 1400, 1700, 2000]);
out.push(sb.gcArcDensestCentre(pack, 600));
// The pack at the far end: the window is clamped inside the line, never past its end.
out.push(sb.gcArcDensestCentre(pack.map((x) => 2000 - x), 600));
// A window wider than the line: the line's middle.
out.push(sb.gcArcDensestCentre([0, 100], 600));
// Evenly spaced: every stretch is as busy, so the middle one (the old centred view).
out.push(sb.gcArcDensestCentre([...Array(41).keys()].map((i) => i * 100), 1000));
console.log(JSON.stringify(out));
"""


def _helper() -> str:
    start = REGIONS.index("  function gcArcDensestCentre(")
    return REGIONS[start : REGIONS.index("\n  }\n", start) + 4]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_densest_window_holds_the_pack() -> None:
    run = subprocess.run(["node", "-e", HELPER_RUN, _helper()], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(run.stdout) == [300, 1700, 50, 2000]
