"""Source text: the camera, click and arrows are canvas JS in the graph files that pytest cannot run.

Trace routes (owner bug I): the camera frames every route, a dashed route is clickable, arrows show the way.

Reads source text because the camera, click and arrowhead wiring is canvas code with no DOM to assert on. `gcTraceRouteAt` is run for real under node with stubbed globals; the camera, click and arrowhead wiring are read from
source (the pixels were measured in the running app: head 12 x 9.6px selected, 9 x 7.2px alternate, constant under zoom).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
OVERLAYS = (JS / "graph-canvas-overlays.js").read_text(encoding="utf-8")
POINTER = (JS / "graph-canvas-pointer.js").read_text(encoding="utf-8")
TRACE = (JS / "graph-trace.js").read_text(encoding="utf-8")


CANVAS = (JS / "graph-canvas.js").read_text(encoding="utf-8")


def _fn(text: str, head: str) -> str:
    start = text.index(head)
    return text[start : text.index("\n  }\n", start) + 5]


def _hit(x: float, y: float, k: float, index: int = 0, curved: bool = False) -> int:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    start = OVERLAYS.index("  function gcTraceRouteAt(")
    body = OVERLAYS[start : OVERLAYS.index("\n  }\n", start) + 5]
    script = f"""
const gcTab = {{ size: "full", tree: null, transform: {{ k: {k} }}, byId: new Map([
  ["a", {{ x: 0, y: 0 }}], ["b", {{ x: 100, y: 0 }}], ["c", {{ x: 0, y: 100 }}]]) }};
let graphTraceRoutes = [{{ steps: [{{ source: "a", target: "b" }}] }}, {{ steps: [{{ source: "a", target: "c" }}] }}];
let graphTraceIndex = {index};
const gcCurvedLinks = () => {str(curved).lower()};
{_fn(CANVAS, "  function gcBowPoint(")}
{_fn(OVERLAYS, "  function gcQuadAt(")}
{body}
console.log(JSON.stringify(gcTraceRouteAt({x}, {y}, gcTab)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_the_other_route_is_hit_within_six_screen_pixels():
    assert _hit(4, 50, 1) == 1
    assert _hit(8, 50, 1) == -1
    assert _hit(8, 50, 0.5) == 1, "the tolerance is in screen pixels: wider in world units when zoomed out"


def test_a_curved_route_is_hit_on_its_curve_not_its_chord():
    """The trace follows the link style (owner, 2026-12-13): a 100-long link bows 14 units, so the chord is no longer under it."""
    assert _hit(50, 0, 1, index=1, curved=True) == -1, "the chord's middle is 7 units from the curve"
    assert _hit(50, -7, 1, index=1, curved=True) == 0, "the curve's middle is hit"
    assert _hit(50, 0, 1, index=1, curved=False) == 0, "straight keeps the chord"


def test_the_chosen_route_is_left_to_the_link_peek():
    assert _hit(50, 2, 1, index=1) == 0
    assert _hit(50, 2, 1, index=0) == -1


def test_a_click_on_a_dashed_route_selects_it_before_the_link_peek():
    assert POINTER.index("GC.gcTraceRouteAt(x, y, s)") < POINTER.index("openGraphLinkPeek(edge, event, s.nodes)")
    assert "selectTraceRoute(route)" in POINTER


def test_the_camera_frames_every_routes_notes_after_a_trace():
    run = TRACE[TRACE.index("async function runTrace()") :]
    assert "graphTraceRoutes.flatMap" in run and "fitGraphToView(s.svg, s.zoom, framed" in run


def test_arrowheads_are_sized_in_screen_pixels():
    assert "const size = (selected ? 6 : 4.5) / k;" in OVERLAYS and "ctx.closePath();" in OVERLAYS
