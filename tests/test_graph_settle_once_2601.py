"""L-graph-2601: a big map that comes to rest is painted once, in bands, behind the plain picture already on screen.

Measured at 2,000 notes and 3,796 links, 1440x900, 4x CPU: when the layout ended, four whole frames
followed each other (no names yet, moved by the fit, the dots' new size, the names in place), 195 to 346 ms
each, 134 to 167 ms of it raster, and the same picture was then painted again in bands for the scene.
Run here under node with the real functions and a fake painter that records what was asked of it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._js_scope import canvas_text

CANVAS = canvas_text()
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    found = re.search(rf"^function {name}\(.*?^\}}", CANVAS, re.S | re.M)
    assert found, name
    return found.group(0)


def _const(name: str) -> str:
    found = re.search(rf"^const {name} = [^\n]*;", CANVAS, re.M)
    assert found, name
    return found.group(0)


def _node(script: str):
    run = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


#: `canvas_text` drops the `GC.` prefixes. `gcDraw` stands in for a frame: `seatOnly` counts a reading, anything else a whole paint. The seating
#: finishes on the reading `seats` names, and moves the camera on the readings in `moves` (the fit).
HOLD = "\n".join(
    [
        "const GC_SLICE_BANDS = 8; const log = []; const jobs = [];",
        "const d3 = { zoomIdentity: { k: 1, x: 0, y: 0 } };",
        "const setTimeout = (fn, ms) => jobs.push(fn); const performance = { now: () => 0 };",
        "let refused = false; let reads = 0;",
        "const gcLightFrame = (s, held) => !refused && (held || s.layoutRunning);",
        "const gcRequestDraw = () => log.push('shown');",
        "const gcWarmCurrent = (s, w) => s.sceneWarm === w && !s.layoutRunning && (s.transform || d3.zoomIdentity) === w.t;",
        "const gcWarmFiner = () => {};",
        "const gcPaintLayer = (s) => (log.push(s.seatOnly ? 'layer names' : 'layer whole'), { canvas: {} });",
        "const gcLayerBand = (s, b, mode) => (log.push(mode + ' band'), ++b.i >= GC_SLICE_BANDS);",
        "function gcDrawLight(s) { [s.lightHold, s.lightAt] = [GC_LIGHT_SEATINGS, null]; log.push('plain'); }",
        "function gcSceneWarm(s) {",
        "  const w = (s.sceneWarm = { t: s.transform || d3.zoomIdentity, scene: null, rest: null, mode: 'rest', b: { i: 0, canvas: null } });",
        "  const next = () => { if (!gcWarmCurrent(s, w) || gcWarmStep(s, w)) return; setTimeout(next); };",
        "  setTimeout(next);",
        "}",
        _const("GC_LIGHT_SEATINGS"),
        _const("gcElsewhere"),
        *(_fn(n) for n in ("gcSeatOnly", "gcLightRelease", "gcLightLift", "gcLightHold", "gcWarmScene", "gcWarmStep")),
        "const gcTokens = {};",
        "function gcDraw(s) {",
        "  log.push(s.seatOnly ? 'names' : 'whole'); reads += 1;",
        "  if (moves.includes(reads)) s.transform = { k: 1, x: reads, y: 0 };",
        "  s.seatJob = reads < seats ? {} : null;",
        "}",
        "const s = { lightHold: 0, dims: { w: 10, h: 10 }, dpr: 1, nodes: [], edges: [], timeCutoff: null, layoutRunning: true, sceneStale: true, seatJob: null };",
        "const frame = () => { if (gcLightHold(s)) return true; log.push('whole'); return false; };",
        "gcDrawLight(s); s.layoutRunning = false;",
    ]
)


@needs_node
def test_a_settled_map_seats_its_names_unseen_then_is_shown_once():
    out = _node(
        "const seats = 3, moves = [2];\n" + HOLD + """
for (let i = 0; i < 3; i++) frame();
const held = s.lightHold > 0;
while (jobs.length && !s.scene) jobs.shift()();
console.log(JSON.stringify({ log, held, after: s.lightHold, rest: Boolean(s.scene && s.scene.rest) }));
"""
    )
    # One plain picture as it settles, one more where the fit moved the camera, and no whole paint at all.
    assert "whole" not in out["log"] and "layer whole" not in out["log"], out["log"]
    assert out["log"].count("names") == 3
    assert out["log"][-10:] == ["layer names"] + ["rest band"] * 8 + ["shown"], out["log"]
    assert out["held"] and out["after"] == 0 and out["rest"]


@needs_node
def test_whatever_needs_the_finished_frame_ends_the_wait():
    out = _node(
        "const seats = 99, moves = [];\n" + HOLD + """
frame(); refused = true;
const got = frame();
console.log(JSON.stringify({ got, hold: s.lightHold, stale: s.sceneStale, last: log.at(-1) }));
"""
    )
    assert out == {"got": False, "hold": 0, "stale": True, "last": "whole"}


@needs_node
def test_a_map_that_keeps_moving_gets_its_whole_frame():
    """The names are seated afresh each time the camera moves; the wait is counted, never endless."""
    out = _node(
        "const seats = 1, moves = Array.from({ length: 50 }, (_, i) => i + 1);\n" + HOLD + """
let n = 0;
while (n < 50 && frame()) { n += 1; s.sceneStale = true; }
console.log(JSON.stringify({ n, limit: GC_LIGHT_SEATINGS, last: log.at(-1) }));
"""
    )
    assert out["n"] < out["limit"] and out["last"] == "whole", out


@needs_node
def test_a_picture_saved_while_it_waits_is_whole():
    """Export PNG paints into a canvas of its own: during the wait it was given the plain picture, with no names."""
    out = _node(
        "const seats = 99, moves = [];\n" + HOLD + """
Object.assign(s, { canvas: {}, size: "full" });
s.ctx = { canvas: s.canvas };
const onScreen = frame(), plain = log.length;
s.ctx = { canvas: {} };
const saved = frame();
console.log(JSON.stringify({ onScreen, saved, drew: log.slice(plain), waits: s.lightHold > 0 }));
"""
    )
    assert out == {"onScreen": True, "saved": False, "drew": ["whole"], "waits": True}


def test_a_picture_saved_while_the_map_moves_is_whole_too():
    light = _fn("gcLightFrame")
    assert "gcElsewhere(s)" in light[: light.index("return false;")]
