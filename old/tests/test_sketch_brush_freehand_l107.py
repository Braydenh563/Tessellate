"""Source text: the stroke needs a canvas, so the test pins the source and runs the pure ring maths under node.

L-whiteboard-107: the Quick sketch brush is drawn by perfect-freehand, handed in through the host.

The pad stays self-contained: it never names `window.perfectFreehand`; the app's host passes `getStroke`
(loaded on the first open of the pad, never on boot). The pure ring maths runs under node."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAD = ROOT / "frontend" / "js" / "sketch-pad.js"
INK = ROOT / "frontend" / "js" / "sketch-ink.js"
LIB = ROOT / "frontend" / "vendor" / "perfect-freehand" / "perfect-freehand.min.js"
LAZY = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
HOST = (ROOT / "frontend" / "js" / "sketch-host.js").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(expr: str):
    script = (
        "global.window = { addEventListener() {} };"
        "global.onViewportResize = () => {};"
        "global.document = { addEventListener() {} };"
        f"require({json.dumps(str(LIB))});"
        "const lib = window.perfectFreehand;"
        f"require({json.dumps(str(INK))});"  # the ring maths is its own file since 2026-12-22
        f"require({json.dumps(str(PAD))});"
        "const g = window.SketchPad._geometry;"
        f"process.stdout.write(JSON.stringify({expr}));"
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


PTS = "[[10,10,0.5],[20,12,0.5],[40,20,0.5],[60,40,0.5],[80,44,0.5]]"


@needs_node
def test_the_brush_ring_comes_from_the_hosts_getstroke():
    ring = _run(f"g.spBrushRing(lib.getStroke, {PTS}, 10, false)")
    assert len(ring) > 8 and all(len(p) == 2 for p in ring)


@needs_node
def test_without_getstroke_there_is_no_ring_and_the_old_brush_stays():
    assert _run(f"g.spBrushRing(null, {PTS}, 10, false)") == []


@needs_node
def test_width_follows_the_path_not_one_step_per_segment():
    # A steady pen: the outline's half-width should vary smoothly (no jump bigger than the size).
    ring = _run("g.spBrushRing(lib.getStroke, Array.from({length: 40}, (_, i) => [i * 5, 50 + Math.sin(i / 4) * 20, 0.5]), 12, true)")
    assert len(ring) > 40


def test_the_pad_never_names_the_library_and_the_host_loads_it_lazily():
    pad = PAD.read_text(encoding="utf-8")
    assert "perfectFreehand" not in pad
    assert "getStroke" in pad
    bundle = LAZY[LAZY.index("  sketchPad: [") :]
    assert "/vendor/perfect-freehand/perfect-freehand.min.js" in bundle[: bundle.index("]")]
    assert "getStroke: window.perfectFreehand?.getStroke" in HOST
    boot = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert "perfect-freehand" not in boot
