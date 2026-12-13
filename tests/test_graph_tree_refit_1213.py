"""Source text: one check reads that the tree branch asks the helper, which no node run of it can
show. A Spread or Gravity change refits a tree, radial or arc the person has not moved (the owner,
2026-12-13: "the arc view doesnt fit properly again"). Their notes are placed by rule, so a slider
is a new picture; the render kept the old camera and, on 41 notes at 2000x1100, a Spread change
from 50 to 80 ran the arc's right end to x 2780 on a 1982px map, the minimap's frame narrower
than the row. Run in node on the real `gcTreeRefits`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RENDER = (ROOT / "frontend" / "js" / "graph-canvas-render.js").read_text(encoding="utf-8")

SCRIPT = r"""
const vm = require("vm");
const prefsMap = { "graph-spread": "50", "graph-gravity": "50" };
const sb = { prefs: { get: (k, d) => (k in prefsMap ? prefsMap[k] : d) }, done: true };
sb.gcAutoFitDone = () => sb.done;
vm.createContext(sb);
vm.runInContext(process.argv[1], sb);
const s = { userZoomed: false };
const out = [];
out.push(sb.gcTreeRefits(s, true));          // a fresh visit frames
out.push(sb.gcTreeRefits(s, false));         // a refresh with the same sliders keeps the camera
prefsMap["graph-spread"] = "80";
out.push(sb.gcTreeRefits(s, false));         // a Spread change refits
out.push(sb.gcTreeRefits(s, false));         // once
prefsMap["graph-gravity"] = "20";
s.userZoomed = true;
out.push(sb.gcTreeRefits(s, false));         // a camera the person moved stays
s.userZoomed = false; sb.done = false;
out.push(sb.gcTreeRefits(s, false));         // a fit not yet done still frames
console.log(JSON.stringify(out));
"""


def _helper() -> str:
    start = RENDER.index("  function gcTreeRefits(")
    return RENDER[start : RENDER.index("\n  }\n", start) + 4]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_slider_change_refits_an_unmoved_tree() -> None:
    run = subprocess.run(["node", "-e", SCRIPT, _helper()], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(run.stdout) == [True, False, True, False, False, True]


def test_the_tree_branch_asks_it() -> None:
    assert re.search(r"if \(s\.tree\) \{[^}]*?if \(gcTreeRefits\(s, reframe\)\) \{", RENDER, re.S)
