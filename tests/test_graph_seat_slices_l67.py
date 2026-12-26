"""Source text: the slice timer, the kept seating and the frame wiring sit inside a canvas frame
no node test can run; the sliced placement itself is run in node below.

L-graph-67: opening the map at 4x CPU on 2,000 notes seated every label in the frame, 118 to 150 ms on
the first frame and 16 to 64 ms on each of the 20 frames after it (g67s.js probe, 2026-12-12).

The seating on a map dear to draw now runs in slices under a time budget between frames, the frame
drawing the last finished seating meanwhile, and a seating cut into slices is the same seating.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from tests.test_graph_label_budget_l65 import KIT, _run

ROOT = Path(__file__).resolve().parent.parent
MORE = (ROOT / "frontend/js/graph-canvas-frame-more.js").read_text(encoding="utf-8")

SCENE = KIT + r"""
let seed = 7; const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
const nodes = []; for (let i = 0; i < 2000; i++) { const d = 700 * Math.sqrt(rnd()), a = 2 * Math.PI * rnd(); nodes.push({ id: i, x: d * Math.cos(a), y: d * Math.sin(a), deg: 0 }); }
const edges = []; for (let i = 0; i < 3800; i++) { const a = nodes[(rnd() * 2000) | 0], b = nodes[(rnd() ** 2 * 2000) | 0]; if (a === b) continue; a.deg++; b.deg++; edges.push({ source: a, target: b }); }
const grid = gcLineGrid({ nodes, edges }, false);
const k = 0.72, w = 1440 / k, h = 900 / k, s = { dotScale: 1 };
const view = nodes.filter((n) => Math.abs(n.x) <= w / 2 && Math.abs(n.y) <= h / 2).sort((a, b) => b.deg - a.deg);
const half = 8 / k, padX = 4 / k, width = 160 / k;
const items = view.slice(0, 120).map((n, i) => { const r = 5; const y = n.y + r + 13 / k;
  return { id: n.id, rank: 2, force: i === 3, landmark: i < 10, cand: true, left: n.x - width / 2 - padX, right: n.x + width / 2 + padX, top: y - half, bottom: y + half, x: n.x, y, alts: gcLabelAlts(n, r, k, width, padX, half) }; });
const discs = view.map((n) => ({ id: n.id, x: n.x, y: n.y, r: 5 }));
const bounds = { left: -w / 2, right: w / 2, top: -h / 2, bottom: h / 2 };
const place = (slice) => gcPlaceLabels(items, discs, (bx, limit) => gcBoxLineCount(grid, bx, limit), [], bounds, 12, slice);
const whole = place(null);
let calls = 0, out = null; const slice = { i: 0, cand: 0, plated: 0, pause: () => (slice.n = (slice.n || 0) + 1) % 3 === 0 };
while (!out && calls < 1000) { out = place(slice); calls += 1; }
console.log(JSON.stringify({ whole: whole.map((b) => [b.id, b.left, b.top]), sliced: out && out.map((b) => [b.id, b.left, b.top]), calls }));
"""


def test_a_seating_cut_into_slices_is_the_same_seating() -> None:
    out = _run(SCENE)
    assert out["whole"], out
    assert out["calls"] > 10, out  # it really was resumed, many times
    assert json.dumps(out["sliced"]) == json.dumps(out["whole"])


def _body(name: str) -> str:
    start = MORE.index(f"function {name}(")
    return MORE[start : MORE.index("\n  }\n", start)]


def test_source_text_a_dear_map_seats_its_names_in_timed_slices_and_draws_the_last_seating_meanwhile() -> None:
    """Source text: the slicing needs a 4x-throttled browser to measure (g67s.js); this pins its shape."""
    seat = _body("gcSeatLabels")
    assert "gcSeatSliced(" in seat and "gcSeatStep(" in seat
    step = _body("gcSeatStep")
    assert re.search(r"gcPlaceLabels\([^;]*job\.slice\)", step), "the placing resumes from its slice"
    run = _body("gcSeatStart")
    assert "GC_SEAT_SLICE_MS" in run and "setTimeout(" in run and "gcRequestDraw(s)" in run
    assert re.search(r"const GC_SEAT_SLICE_MS = (\d+);", MORE) and int(re.search(r"const GC_SEAT_SLICE_MS = (\d+);", MORE).group(1)) <= 20
    kept = _body("gcSeatSliced")
    assert "kept.sig === sig" in kept, "an unchanged seating is reused, not seated again"


def test_a_finished_seating_moves_a_waiting_fit_before_it_asks_for_a_frame():
    """L-graph-2601: the names frame and the refit frame were two full redraws; the fit goes first, so one draws both."""
    run = _body("gcSeatStart")
    assert run.index("s.seatKept = ") < run.index("GC.gcFitWhenSeated(s, job.placed)") < run.index("gcRequestDraw(s)")


def test_a_first_seating_of_a_hundred_notes_runs_in_slices() -> None:
    """L-graph-6800: the first drawing seated every name in its one frame; later frames of a small map still do."""
    consts = "\n".join(re.findall(r"const GC_SEAT_(?:SLICE_NODES|FIRST_NODES) = \d+;", MORE))
    script = consts + r"""
const gcTickSnaps = () => false, gcKeyboardId = () => null;
""" + _body("gcSeatSlices") + r"""
}
const ask = (n, kept, over = {}) => gcSeatSlices({ s: { size: "full", nodes: Array(n), seatKept: kept, ...over } });
console.log(JSON.stringify([ask(250, null), ask(250, {}), ask(20, null), ask(1000, {}), ask(250, null, { hoveredId: 1 })]));
"""
    assert _run(script) == [True, False, False, True, False]


def test_source_text_the_first_building_of_the_names_stops_when_its_slice_is_up() -> None:
    """Source text: L-graph-8550, 3,000 notes at 2x CPU built every name in one 139 to 164 ms step of the first seating;
    the builder needs a canvas, so this pins that the step hands it the slice's clock and keeps what it has made."""
    assert "job.making ||= gcLabelItems(" in _body("gcSeatStep") and "job.items = job.making(pause)" in _body("gcSeatStep")
    assert "pause && made % GC_ITEMS_PER_LOOK" in _body("gcLabelItems")
