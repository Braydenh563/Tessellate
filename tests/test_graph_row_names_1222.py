"""Names of layouts whose dots stand in rows (graph-row-names.js; owner, 2026-12-22).

Seen: an arc's names hung at four depths with no pattern, most dots had none and each was cut to about ten
letters with the space under them empty. The seater is pure once its kit is given, so it runs in node here; the
drawing itself is measured by a browser sweep.
"""

import json
import subprocess

import pytest

from tests._app_js import script_file_text
from tests.test_graph_timeline_l115 import JS, NODE, needs_node

KIT = """
globalThis.window = globalThis;
globalThis.graphMinimapQueuePaint = () => {};
const walls = [];
window.GraphCanvasKit = {
  gcDotR: () => 4, gcFitInsets: () => ({}), gcKeyboardId: (s) => s.keyId ?? null, gcTab: {}, gcVisibleAtTime: () => true,
  gcLabelWidth: (t) => t.length * 6.4, gcLabelCut: (t, n) => (t.length > n ? t.slice(0, n - 1).trimEnd() + '…' : t),
  gcNameWeight: (n) => n.links || 0, gcOverlayBoxes: () => walls, gcCat: { cardBoxes: () => [] },
};
"""

BODY = """
const GC = window.GraphCanvasKit;
const row = (count, step, down = false) => Array.from({ length: count }, (_, i) => ({ id: i ? 'n' + i : 'root', x: down ? 190 : 60 + i * step, y: down ? 60 + i * step : 300, isGroup: i % 9 === 0, links: i % 5, preview: i % 9 ? 'A note of some length ' + i : 'Heading ' + i }));
const seat = (nodes, tree, w, h, more = {}) => {
  const s = { nodes, tree: { rowNames: 'slant', slant: 45, ...tree }, dims: { w, h }, hoveredId: null, ...more };
  const book = {};
  const t = more.t || { x: 0, y: 0, k: 1 };
  const f = { s, k: t.k, t, hl: { active: false, current: null, searchOk: () => false }, focusId: null, labelsOn: more.labelsOn ?? true };
  return GC.gcRowNames(f, nodes, book);
};
const axes = (p) => p.map((a, i) => { const b = p[(i + 1) % 4], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [-(b[1] - a[1]) / L, (b[0] - a[0]) / L]; });
const hit = (p, q, pad) => [...axes(p), ...axes(q)].every(([x, y]) => { const f = (z) => z.map((v) => v[0] * x + v[1] * y), a = f(p), b = f(q); return Math.max(...a) - pad > Math.min(...b) && Math.max(...b) - pad > Math.min(...a); });
const clashes = (names) => names.reduce((n, a, i) => n + names.slice(i + 1).filter((b) => hit(a.poly, b.poly, 0.5)).length, 0);
const box = (b) => [[b.left, b.top], [b.right, b.top], [b.right, b.bottom], [b.left, b.bottom]];
const say = (v) => console.log(JSON.stringify(v));
"""


def _run(body: str):
    script = "\n".join([KIT, (JS / "graph-row-names.js").read_text(encoding="utf-8"), BODY, body])
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_every_dot_of_a_row_has_its_name_on_one_line_at_one_slant():
    got = _run(
        """
const names = seat(row(55, 23), {}, 1500, 700);
say({ n: names.length, lines: [...new Set(names.map((b) => b.y))].length, turns: [...new Set(names.map((b) => b.angle))].length, clashes: clashes(names), cut: names.filter((b) => b.text.includes('…')).length, bold: names.filter((b) => b.bold).length, under: names.every((b) => b.y > 304) });
"""
    )
    assert got == {"n": 55, "lines": 1, "turns": 1, "clashes": 0, "cut": 0, "bold": 7, "under": True}


@needs_node
@pytest.mark.parametrize("step", [15, 9, 5])
def test_a_crowded_row_is_thinned_evenly_with_the_headings_first(step):
    got = _run(
        f"""
const nodes = row(120, {step});
const names = seat(nodes, {{ slant: 60 }}, 2000, 700);
const heads = nodes.filter((n) => n.isGroup).length;
const xs = names.map((b) => b.x).sort((a, b) => a - b);
const gaps = xs.slice(1).map((x, i) => x - xs[i]);
say({{ n: names.length, bold: names.filter((b) => b.bold).length, heads, clashes: clashes(names), widest: Math.max(...gaps) }});
"""
    )
    assert got["bold"] == got["heads"]
    assert got["clashes"] == 0
    assert got["widest"] <= 3 * max(step, 14.8), "no long bare stretch between two names"


@needs_node
def test_names_are_cut_only_where_the_map_or_a_card_over_it_ends():
    got = _run(
        """
const nodes = row(40, 23);
const open = seat(nodes, {}, 1200, 400);
walls.push({ left: 700, right: 1100, top: 340, bottom: 420 });
const carded = seat(nodes, {}, 1200, 700);
say({ foot: Math.max(...open.map((b) => b.bottom)), cut: open.some((b) => b.text.includes('…')), far: open.filter((b) => b.x < 600).every((b) => b.bold || b.text.length > 12), hits: carded.filter((b) => hit(b.poly, box(walls[0]), 0.5)).length, whole: carded.filter((b) => b.x < 450 && b.text.includes('…')).length });
"""
    )
    assert got["cut"] and got["foot"] <= 400
    assert got["far"]
    assert got["hits"] == 0 and got["whole"] == 0


@needs_node
def test_a_row_down_a_phone_names_its_dots_level_beside_them():
    got = _run(
        """
const names = seat(row(55, 7.7, true), { vertical: true }, 362, 560);
say({ n: names.length, bold: names.filter((b) => b.bold).length, turn: names[0].angle, right: Math.max(...names.map((b) => b.right)), xs: [...new Set(names.map((b) => b.x))].length, clashes: clashes(names) });
"""
    )
    assert got["n"] >= 24 and got["bold"] == 7
    assert got["turn"] == 0 and got["xs"] == 1
    assert got["right"] <= 360 and got["clashes"] == 0


@needs_node
def test_a_pointed_note_is_named_with_names_off_and_no_room():
    got = _run(
        """
const nodes = row(80, 6);
const off = seat(nodes, { rowNames: 'beside' }, 700, 700, { labelsOn: false, hoveredId: 'n40' });
const none = seat(nodes, {}, 700, 700, { labelsOn: false });
say({ off: off.map((b) => [b.id, b.text, b.over]), none: none.length });
"""
    )
    assert got["off"] == [["n40", "A note of some length 40", True]]
    assert got["none"] == 0


@needs_node
def test_a_name_with_no_room_beside_its_dot_stands_off_it_on_a_line():
    got = _run(
        """
const nodes = [0, 1, 2].map((i) => ({ id: 'n' + i, x: 200 + i * 34, y: 300, links: 3 - i, preview: 'A note of some length' }));
const names = seat(nodes, { rowNames: 'beside' }, 700, 700);
say({ n: names.length, leads: names.filter((b) => b.lead).length, clashes: clashes(names), dots: names.filter((b) => nodes.some((n) => n.id !== b.id && n.x + 4 > b.left && n.x - 4 < b.right && n.y + 4 > b.top && n.y - 4 < b.bottom)).length });
"""
    )
    assert got["n"] == 3 and got["leads"] >= 1
    assert got["clashes"] == 0 and got["dots"] == 0


def test_the_layout_chip_is_shown_before_the_map_is_fitted():
    """On a phone it puts the bar on a second row, which the fit then kept no room for: the first notes stood under it."""
    code = script_file_text("graph-canvas-render.js")
    assert code.index("GC.graphSyncLayoutChip(s.layoutKind)") < code.index("frameTree(s.svg")


SUBWAY = """
const make = (n, cats) => {
  const nodes = [], degree = new Map(), near = new Map(), links = [];
  for (let i = 0; i < n; i++) nodes.push({ id: i + 1, category: 'Cat ' + (i % cats), preview: 'A note of some length ' + i, links: i % 5 });
  for (let i = 0; i + 7 < n; i += 3) { links.push([i + 1, i + 8]); for (const [a, b] of [[i + 1, i + 8], [i + 8, i + 1]]) { near.set(a, (near.get(a) || new Set()).add(b)); degree.set(a, near.get(a).size); } }
  return { nodes, info: { degree, near }, links };
};
const S = window.gcLayouts.subway;
const show = (n, cats, room) => {
  const { nodes, info, links } = make(n, cats);
  const tree = S.layout(nodes, room.width, room.height, info);
  tree.fill(room);
  const [a, b] = tree.frame, k = Math.min(1, room.width / (b.x - a.x), room.height / (b.y - a.y));
  const names = tree.rowNames ? seat(tree.nodes, tree, room.width, room.height, { t: { x: -a.x * k, y: -a.y * k, k } }) : [];
  const c = room.corner || { right: -99, bottom: -99 }, by = new Map(tree.nodes.map((p) => [p.id, p]));
  const heads = tree.subway.labels.slice(0, tree.subway.lines.length).map(([left, top, right, bottom]) => box({ left, top, right, bottom }));
  const dots = tree.nodes.map((p) => box({ left: p.x - 4, right: p.x + 4, top: p.y - 4, bottom: p.y + 4 }));
  const routes = links.map(([p, q]) => S.route(by.get(p), by.get(q), tree.subway.labels, true));
  return { k, names: names.length, clashes: clashes(names), heads: names.filter((x) => heads.some((h) => hit(x.poly, h, 0.5))).length, dots: names.filter((x) => dots.some((d) => hit(x.poly, d, 0.5))).length,
    under: tree.nodes.filter((p) => (p.x - a.x) * k < c.right && (p.y - a.y) * k < c.bottom).length, crossed: routes.filter((r) => r.some(([x, y]) => x < c.right && y < c.bottom)).length,
    out: tree.nodes.filter((p) => p.x < a.x || p.x > b.x || p.y < a.y || p.y > b.y).length };
};
"""


def _subway(body: str):
    files = "\n".join((JS / f).read_text(encoding="utf-8") for f in ("graph-row-names.js", "graph-subway.js"))
    script = "\n".join([KIT, "window.gcLayouts = {};", files, BODY, SUBWAY, body])
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
@pytest.mark.parametrize("notes,room", [(42, "{ width: 986, height: 353, corner: null }"), (42, "{ width: 1405, height: 689, corner: { right: 186, bottom: 134 } }"), (198, "{ width: 1405, height: 689, corner: { right: 186, bottom: 134 } }")])
def test_every_subway_station_has_its_name_while_there_is_room(notes, room):
    """Seen: 5 of 42 stations named, on a map that took 16% of the free area."""
    got = _subway(f"say(show({notes}, {9 if notes > 100 else 12}, {room}));")
    assert got == {"k": 1, "names": notes, "clashes": 0, "heads": 0, "dots": 0, "under": 0, "crossed": 0, "out": 0}


@needs_node
@pytest.mark.parametrize("notes,room,least", [(42, "{ width: 362, height: 451, corner: null }", 15), (200, "{ width: 986, height: 353, corner: null }", 40), (1000, "{ width: 986, height: 353, corner: { right: 186, bottom: 134 } }", 20)])
def test_a_subway_too_big_for_that_is_packed_whole_beside_the_minimap(notes, room, least):
    """Packed, it named 0 of 42 on a phone, 4 of 200 and 3 of 1,000 at 1000x513: its names now stand beside their dots."""
    got = _subway(f"say(show({notes}, 12, {room}));")
    assert got["names"] >= least and got["clashes"] == 0 and got["heads"] == 0
    assert got["under"] == 0 and got["out"] == 0
    assert 0.2 < got["k"] <= 1


@needs_node
def test_every_category_is_named_before_the_notebook_where_the_two_stand_too_close():
    """On a phone the notebook's dot stood 8 px from the first category's and took its place: 11 of 12 were named."""
    got = _run(
        """
const nodes = row(40, 8, true);
nodes[1].isGroup = true;
nodes[1].preview = 'First';
const ids = seat(nodes, { slant: 0, vertical: true }, 380, 700).map((b) => b.id);
say({ first: ids.includes('n1'), root: ids.includes('root') });
"""
    )
    assert got == {"first": True, "root": False}


@needs_node
def test_a_name_beside_its_dot_keeps_off_what_the_layout_writes_itself():
    got = _run(
        """
const nodes = [{ id: 'a', x: 100, y: 100, preview: 'A note of some length' }];
const at = (nameWalls) => seat(nodes, { rowNames: 'beside', nameWalls }, 700, 700).map((b) => b.align);
say([at(null), at([[120, 90, 400, 110]])]);
"""
    )
    assert got[0] == ["left"]
    assert got[1] != ["left"], "a line's own name is in the way on the right"
