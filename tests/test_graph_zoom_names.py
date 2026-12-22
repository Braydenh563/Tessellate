"""L-graph-36: zooming in on a big map brings names.

Measured on the 500-note fixture (1422x801) before the change: 0 names of 230
notes in view at k 2, 1 of 87 at k 3.5. Three causes, each guarded here: dots
grew with the zoom, so they covered a third of the canvas at every zoom and no
place ever came free; a segment under several grid cells was counted once per
cell, so a name over two lines read as six; and an ordinary name was refused
any place crossing a line, which on a map of long links is every place.
"""

import json
import re
import shutil
import subprocess

import pytest
from tests._js_scope import canvas_text

CANVAS = canvas_text()


def _function(name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", CANVAS).start() + 1
    return CANVAS[start : CANVAS.index("\n}\n", start) + 2]


def _const(name: str) -> str:
    return re.search(rf"\nconst {name} = [^\n]+\n", CANVAS).group(0)


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


KIT = (
    "const gcTab = {}; const gcVisibleAtTime = () => true; const GC = { gcVisibleAtTime, gcDotGrid };\n"
    + "".join(_const(n) for n in ("GC_LINE_CELL", "GC_LABEL_ZOOM_SHARE", "GC_RING_ANGLES", "GC_DOT_CROWD", "GC_DOT_CROWD_MIN"))
    + "const gcClipT = [0, 1];\n"
    + "".join(
        _function(n)
        for n in (
            "gcDotScale", "gcDotR", "gcLineGrid", "gcClipEdge", "gcBoxLineCount",
            "gcDotGrid", "gcPlaceLabels", "gcClampBox", "gcLabelRing", "gcLabelAlts",
        )
    )
)


def test_past_the_name_zoom_a_dot_keeps_its_size_on_screen() -> None:
    out = _run(KIT + "console.log(JSON.stringify([1, 1.4, 2, 3.5].map((k) => 10 * gcDotScale(k, 1.4) * k)))")
    assert out[0] == 10 and abs(out[1] - 14) < 1e-9
    assert all(abs(px - 14) < 1e-9 for px in out[2:]), out


def test_a_line_through_a_box_over_several_cells_counts_once() -> None:
    # A short link from (40, 20) to (60, 20) is one piece filed under two
    # cells (the border is at 48); a box spanning both crosses it once.
    script = KIT + (
        "const a = { x: 40, y: 20 }, b = { x: 60, y: 20 };"
        "const grid = gcLineGrid({ nodes: [a, b], edges: [{ source: a, target: b }] }, false);"
        "console.log(gcBoxLineCount(grid, { left: 30, right: 70, top: 10, bottom: 30 }));"
    )
    assert _run(script) == 1


def _crossing(cross: bool) -> list:
    # Each note's only clear places cross a line; two notes, so the half cap is one.
    script = KIT + (
        "const a = { x: 0, y: -50 }, b = { x: 0, y: 50 }, c = { x: 300, y: -50 }, d = { x: 300, y: 50 };"
        "const grid = gcLineGrid({ nodes: [a, b, c, d], edges: [{ source: a, target: b }, { source: c, target: d }] }, false);"
        f"const box = (id, x) => ({{ id, rank: 2, force: false, landmark: false, cross: {json.dumps(cross)},"
        " left: x - 20, right: x + 20, top: 15, bottom: 25, x, y: 20, alts: [] });"
        "const discs = [{ id: 1, x: 0, y: 0, r: 5 }, { id: 2, x: 300, y: 0, r: 5 }];"
        "console.log(JSON.stringify(gcPlaceLabels([box(1, 0), box(2, 300)], discs,"
        " (bx, limit) => gcBoxLineCount(grid, bx, limit)).map((p) => p.id)));"
    )
    return _run(script)


def test_zoomed_in_a_name_crosses_a_line_until_half_the_notes_in_view_are_named() -> None:
    assert _crossing(False) == []
    assert _crossing(True) == [1]


def test_zoomed_to_two_a_500_note_map_names_a_share_of_the_notes_in_view() -> None:
    # The fixture's shape, seeded: 500 notes over about 1,100 world units
    # square, 1,378 links between random notes, a 1422x801 window at k 2 on
    # the middle, the renderer's places (`gcLabelAlts`) and rank order.
    script = KIT + r"""
let seed = 7; const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
const nodes = []; for (let i = 0; i < 500; i++) nodes.push({ id: i, x: 200 + rnd() * 1100, y: -130 + rnd() * 1130, r: 5 + rnd() * 10, deg: 0 });
const edges = []; for (let i = 0; i < 1378; i++) { const a = nodes[(rnd() * 500) | 0], b = nodes[(rnd() * 500) | 0]; if (a === b) continue; a.deg++; b.deg++; edges.push({ source: a, target: b }); }
const grid = gcLineGrid({ nodes, edges }, false);
const share = (k, crossOn) => {
  const s = { dotScale: crossOn ? gcDotScale(k, 1.4) : 1 };
  const w = 1422 / k, h = 801 / k, cx = 750, cy = 435;
  const view = nodes.filter((n) => Math.abs(n.x - cx) <= w / 2 && Math.abs(n.y - cy) <= h / 2).sort((a, b) => b.deg - a.deg);
  const half = 6 / k + 2 / k, padX = 4 / k, width = 96 / k;
  const items = view.map((n) => { const r = gcDotR(n, s); const y = n.y + r + 13 / k;
    return { id: n.id, rank: 2, force: false, landmark: false, cross: crossOn, left: n.x - width / 2 - padX, right: n.x + width / 2 + padX, top: y - half, bottom: y + half, x: n.x, y, alts: gcLabelAlts(n, r, k, width, padX, half) }; });
  const discs = view.map((n) => ({ id: n.id, x: n.x, y: n.y, r: gcDotR(n, s) }));
  const bounds = { left: cx - w / 2, right: cx + w / 2, top: cy - h / 2, bottom: cy + h / 2 };
  return gcPlaceLabels(items, discs, (bx, limit) => gcBoxLineCount(grid, bx, limit), [], bounds).length / view.length;
};
console.log(JSON.stringify({ before: share(2, false), k2: share(2, true), k267: share(2.67, true), k35: share(3.5, true) }));
"""
    out = _run(script)
    # Measured: 0 before; at k 2, 2.67 and 3.5 the half cap (0.50, 0.50, 0.51).
    assert out["before"] < 0.05, out
    assert min(out["k2"], out["k267"], out["k35"]) >= 0.45, out
