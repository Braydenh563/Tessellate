"""The framing runs in node with the camera and the reveal stubbed; the wiring is source text. The numbers
measured at 4x CPU on 2,000 notes are in the commit body (L-graph-84).

A page's first open of the map, with every note's settled spot kept in this browser (`graphPositions`),
already started the layout at rest from those spots, but the canvas stayed hidden until the worker's
first answer came back to frame it. The render now
frames the saved spots itself, instantly, while the canvas is still hidden, and reveals on the frame that
balances that fit (INBOX 738: "compute the fit from ... the saved layout before the first paint"). The
worker's answer is the same spots, so it does not frame again. A note without a saved spot keeps the
warm-up and the worker's framing as before.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._js_scope import canvas_text

CANVAS = canvas_text()


def _fn(name: str) -> str:
    found = re.search(rf"^function {name}\(.*?^\}}", CANVAS, re.S | re.M)
    assert found, name
    return found.group(0)


def _frame(opacity: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = (
        "const calls = []; let fitDone = false;\n"
        "const fitGraphToView = (svg, zoom, nodes, w, h, instant) => calls.push(['fit', nodes.length, w, h, instant]);\n"
        "const gcSetAutoFitDone = (s, on) => { fitDone = on; };\n"
        #: The kit's `GC.` prefix is unwrapped away in `canvas_text`.
        "const gcRevealAfterBalance = () => calls.push(['reveal']);\n"
        + _fn("gcFrameSaved")
        + f"\nconst s = {{ canvas: {{ style: {{ opacity: {json.dumps(opacity)} }} }}, svg: 1, zoom: 2, dims: {{ w: 800, h: 600 }} }};\n"
        "const framed = gcFrameSaved(s, [{ x: 1, y: 2 }, { x: 3, y: 4 }]);\n"
        "console.log(JSON.stringify({ framed, calls, fitDone, fittedOnce: Boolean(s.fittedOnce) }));"
    )
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_hidden_first_open_is_framed_on_the_saved_spots_before_it_shows() -> None:
    out = _frame("0")
    assert out["framed"] is True
    assert out["calls"] == [["fit", 2, 800, 600, True], ["reveal"]]
    #: The worker's first tick and its end then leave the camera alone (`gcFitOnTick`, `gcOnWorkerEnd`).
    assert out["fitDone"] is True and out["fittedOnce"] is True


def test_a_map_already_on_screen_is_not_framed_again() -> None:
    out = _frame("")
    assert out == {"framed": False, "calls": [], "fitDone": False, "fittedOnce": False}


def test_only_the_kept_positions_covering_every_note_frame_early() -> None:
    at = CANVAS.index("async function renderGraphCanvas(")
    body = CANVAS[at : CANVAS.index("\n}\n", at)]
    assert "const fromCache = Boolean(viewPositions) && viewPositions !== graphPendingViewPositions && viewPositions !== back;" in body
    assert "if (fromCache && !unplacedByView && reframe) gcFrameSaved(s, nodes);" in body
    assert body.index("gcStartWorker(nodes, lines.main") < body.index("gcFrameSaved(s, nodes)")
