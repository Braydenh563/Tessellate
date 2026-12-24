"""The Timeline fills the room it is given and says where its dates are squeezed (owner, 2026-12-22).

The owner's window (about 1000 by 513) showed the drawing in 340 of 820 free px, one month's twelve notes in a
knot beside bare months, and five names for 42 notes. The maths is pure and runs in node; the names on the
canvas are measured by a browser sweep.
"""

import json
import subprocess

import pytest
from tests.test_graph_timeline_l115 import JS, NODE, needs_node

from tests._app_js import script_file_text

PRELUDE = """
globalThis.window = globalThis; window.gcLayouts = {};
"""

BODY = """
const T = window.gcLayouts.timeline;
const DAY = 86400000;
const at = (y, m, d) => Date.UTC(y, m, d);
// 42 notes: twelve in one July fortnight, then a busy August and September, then six in three quiet months.
const days = [];
for (let i = 0; i < 12; i++) days.push(at(2026, 6, 1 + i));
for (let i = 0; i < 24; i++) days.push(at(2026, 7, 1 + i * 2));
for (let i = 0; i < 6; i++) days.push(at(2026, 9, 8 + i * 13));
const build = () => days.map((t, i) => ({ id: i + 1, r: 6, category: 'C', preview: 'A note of some length ' + i, created_at: new Date(t).toISOString() }));
const links = (nodes) => Array.from({ length: 10 }, (_, i) => ({ source: nodes[i], target: nodes[i * 3 + 9], kind: 'link' }));
const lay = (room) => {
  const tree = T.layout(build(), 1000, 700, null);
  tree.links = links(tree.nodes);
  tree.fill(room);
  return tree;
};
"""


def _run(body: str):
    script = "\n".join([PRELUDE, (JS / "graph-timeline.js").read_text(encoding="utf-8"), BODY, body])
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
@pytest.mark.parametrize(("width", "height"), [(986, 353), (1422, 689), (362, 451)])
def test_the_drawing_fills_its_room_with_the_date_line_at_the_foot(width, height):
    got = _run(
        f"""
const room = {{ width: {width}, height: {height}, corner: null }};
const tree = lay(room);
const xs = tree.nodes.map((n) => n.x), ys = tree.nodes.map((n) => n.y);
const tops = tree.links.map((l) => tree.box(l)[1]);
const [a, b] = tree.frame;
console.log(JSON.stringify({{ left: Math.min(...xs), right: Math.max(...xs), low: Math.max(...ys), apex: Math.min(...tops), axis: tree.timeline.axisY, over: tree.timeline.over, w: b.x - a.x, h: b.y - a.y }}));
"""
    )
    k = 1 / got["over"]
    #: The owner, 2026-12-23, of the drawing at the screen's own size: "a little too close". A little smaller than
    #: the screen now, and the end notes stand off its edges; the figures below are what is seen.
    #: Smaller again on 2026-12-24 (the owner: "the timeline graph fit is still a little large"): 1.4 screens, wider sides.
    assert 0.65 <= k <= 0.75, "42 notes are laid out larger than the screen"
    got = {name: value * k for name, value in got.items()}
    assert got["w"] <= width + 1 and got["h"] <= height + 1
    assert min(40, width * 0.04) <= got["left"] <= 100 and width - 100 <= got["right"] <= width - 16
    assert height - 34 <= got["axis"] <= height - 14
    assert got["low"] < got["axis"] - 6
    assert 0 <= got["apex"] <= 0.36 * height, "the longest arc reaches up into the free height"


@needs_node
def test_an_empty_month_is_drawn_short_and_the_line_says_so():
    got = _run(
        """
const tree = lay({ width: 986, height: 353, corner: null });
const tl = tree.timeline;
const x = (y, m, d) => tl.xOf(at(y, m, d));
const nodes = tree.nodes;
const gaps = nodes.slice(1).map((n, i) => n.x - nodes[i].x);
console.log(JSON.stringify({ july: x(2026, 7, 1) - x(2026, 6, 1), november: x(2026, 11, 1) - x(2026, 10, 1), breaks: tl.breaks.map((b) => b.x), line: T.line({ tree }), months: tl.ticks.map((t) => t.label), fortnight: x(2026, 6, 12) - x(2026, 6, 1), rising: gaps.every((g) => g >= -0.001) }));
"""
    )
    assert got["rising"], "no note stands before an older one"
    assert got["november"] < 986 / 8 < got["july"]
    assert got["fortnight"] > 986 / 6, "a crowded fortnight has room for its notes"
    assert got["breaks"], "a stretch drawn short wears a break"
    assert all(b - a >= 100 for a, b in zip(got["breaks"], got["breaks"][1:], strict=False))
    assert "break in the line" in got["line"]
    assert got["months"] == ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@needs_node
def test_the_minimap_costs_only_the_corner_it_covers():
    got = _run(
        """
const free = lay({ width: 1422, height: 689, corner: null });
const under = lay({ width: 1422, height: 689, corner: { right: 194, bottom: 560 } });
const hit = under.nodes.filter((n) => n.x - n.r < 194 && n.y - n.r < 560).length;
console.log(JSON.stringify({ hit, first: Math.min(...under.nodes.map((n) => n.x)) / under.timeline.over, left: under.timeline.left, freeLeft: free.timeline.left }));
"""
    )
    assert got["hit"] == 0
    assert got["first"] <= 100, "the first dates run on under the minimap"
    assert got["left"] == got["freeLeft"]


@needs_node
def test_every_name_is_given_room_where_the_rows_can_hold_them():
    got = _run(
        """
const tree = lay({ width: 1422, height: 689, corner: null });
const rows = new Map();
for (const n of tree.nodes) rows.set(n.y, [...(rows.get(n.y) || []), n]);
let least = Infinity;
for (const row of rows.values()) row.sort((a, b) => a.x - b.x).slice(1).forEach((n, i) => { least = Math.min(least, n.x - row[i].x); });
const ys = [...rows.keys()].sort((a, b) => a - b);
console.log(JSON.stringify({ least, rows: ys.length, gaps: ys.slice(1).map((y, i) => y - ys[i]) }));
"""
    )
    assert got["least"] >= 23 * 6.4, "a name of 23 letters fits before the next dot"
    assert max(got["gaps"]) - min(got["gaps"]) < 0.01, "no bare band between the rows"


@needs_node
def test_zooming_in_brings_out_the_weeks_and_then_the_weekdays():
    got = _run(
        """
const tl = lay({ width: 986, height: 353, corner: null }).timeline;
const near = (k) => { const m = T.marks(tl, k); const all = [...m.main, ...m.fine].sort((a, b) => a.x - b.x); return { labels: m.fine.map((f) => f.label), tight: all.slice(1).some((t, i) => (t.x - all[i].x) * k < (t.label.length + all[i].label.length) * 3) }; };
console.log(JSON.stringify([near(1), near(4), near(12)]));
"""
    )
    assert len(got[1]["labels"]) > len(got[0]["labels"])
    assert any(label[:3] in {"Mon", "Tue", "Wed"} for label in got[2]["labels"])
    assert not any(step["tight"] for step in got), "no two marks touch"


@needs_node
def test_the_dates_stay_in_view_when_a_zoom_takes_the_line_off_the_map():
    """Zoomed in four times at 1000x513 the date line was at 1,054 px of a 455 px map: no date anywhere."""
    got = _run(
        """
const tree = lay({ width: 986, height: 353, corner: null });
const y = tree.timeline.axisY, foot = (t) => { const s = { tree, transform: t }; return tree.foot(s) * t.k + t.y; };
tree.home = { x: 0, y: 52, k: 1 };
console.log(JSON.stringify([foot({ x: 0, y: 52, k: 1 }) - 52 - y, foot({ x: -900, y: -600, k: 4 }) - 52 - y, foot({ x: 0, y: -60, k: 1 }) + 60 - y]));
"""
    )
    assert got == pytest.approx([0, 0, 0], abs=1e-9), "at home, pinned to the same place under a zoom, and carried up with the map"
    code = script_file_text("graph-canvas-frame.js")
    assert code.index("GC.gcDrawRefMarks(f, drawn)") < code.index("gcDrawFront(f);"), "over the dots, not under them"


def test_the_fit_lays_a_filling_layout_out_for_the_free_room():
    assert "GraphCanvasKit.gcFrameFilled(svg, zoomBehavior, width, height, instant)" in script_file_text("graph-layout.js")
    assert "gcFitInsets(s, false)" in script_file_text("graph-row-names.js").split("function gcFillRoom", 1)[1][:200]
