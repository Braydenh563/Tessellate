"""Source text: the wiring and the stored switches only; the lines and the bubbles run here in node.

The graph as a picture to read first (L-general-718; the owner, 2026-12-22: "my graph looks really busy again"):
the main lines a Force map draws, and the one bubble per category it becomes zoomed far out. Both run here in node.

Measured in the running app at 1440x900 on random links, the worst case: lines drawn per note at 48, 500 and 2,000
notes 1.35, 1.44 and 1.90 before, 0.92, 0.94 and 0.98 after; crossings 67, 14,495 and 540,586 before, 13, 1,381 and
49,137 after."""

import json
import re
import subprocess
from pathlib import Path

from tests._js_scope import canvas_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"

HEAD = """
const window = { GraphCanvasKit: { s: { gcTokens: {} }, gcCat: {}, gcStill: () => true, gcTab: null, gcHighlight: () => ({ active: false }),
  gcEl: () => ({ checked: globalThis.on ?? true }), gcFitInsets: () => ({ top: 60, right: 0, bottom: 60, left: 0 }) } };
const GC = window.GraphCanvasKit;
globalThis.prefs = { get: (key, other) => globalThis.stored ?? other };
let graphFocusModeId = null, traceFromNode = null, graphPopupId = null, graphKeyboardId = null;
"""


def _node(file: str, script: str):
    code = HEAD + (JS / file).read_text(encoding="utf-8") + script
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


MAP = """
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const cat = (id) => id % 10, edges = [];
for (let i = 0; i < 950; i++) { const a = Math.floor(rnd() * 500), b = Math.floor(rnd() * 500); if (a !== b) edges.push({ source: a, target: b, kind: 'link' }); }
const groups = (list) => { const up = Array.from({ length: 500 }, (_, i) => i); const f = (i) => (up[i] === i ? i : (up[i] = f(up[i]))); for (const e of list) up[f(e.source)] = f(e.target); return new Set(up.map((_, i) => f(i))).size; };
"""


def test_a_big_map_draws_under_one_line_a_note_and_joins_what_was_joined() -> None:
    got = _node(
        "graph-canvas-lines.js",
        MAP
        + """
const { main, rest } = GC.gcMainLines(edges, cat);
console.log(JSON.stringify({ all: edges.length, main: main.length, rest: rest.length, was: groups(edges), now: groups(main) }));""",
    )
    assert got["main"] < 500 <= got["all"] and got["main"] + got["rest"] == got["all"]
    assert got["was"] == got["now"], "two notes joined in the notebook are joined on the map"


def test_a_line_that_says_something_is_always_drawn_and_a_link_inside_a_category_comes_first() -> None:
    got = _node(
        "graph-canvas-lines.js",
        """
const plain = (a, b, more) => ({ source: a, target: b, kind: 'link', ...more });
const edges = [plain(1, 2), plain(2, 11), plain(1, 11), plain(1, 2, { reason: 'because' }), plain(2, 1, { reason: 'shared words', reason_confidence: 0.4 }),
  plain(1, 2, { link_type: 'supports' }), { source: 1, target: 2, kind: 'similar' }];
const { main } = GC.gcMainLines(edges, (id) => id % 10, { all: 0 });
console.log(JSON.stringify(main.map((e) => edges.indexOf(e))));""",
    )
    assert got == [2, 3, 5, 6], "own words, a type and a kind switched on stay; of the plain ones the 1 to 11 link is inside a category"


def test_a_small_map_and_all_lines_leave_nothing_out() -> None:
    got = _node(
        "graph-canvas-lines.js",
        MAP
        + """
const small = GC.gcMainLines(edges.slice(0, 60), cat).rest.length, first = GC.gcLinesMode();
globalThis.stored = 'all';
console.log(JSON.stringify({ small, first, all: GC.gcMainLines(edges, cat, { mode: GC.gcLinesMode() }).rest.length }));""",
    )
    assert got == {"small": 0, "first": "main", "all": 0}


def test_the_links_left_out_stay_in_the_counts_and_come_back_on_hover() -> None:
    canvas = canvas_text()
    assert "gcStartWorker(nodes, lines.main," in canvas
    assert "gcDressNodes(next, nodes, visibleEdges, adj);" in canvas, "a dot's size and neighbours count every link"
    got = _node(
        "graph-canvas-lines.js",
        """
const s = { edges: [1, 2], restEdges: [3] };
const all = GC.gcAllLines(s);
console.log(JSON.stringify({ all, kept: GC.gcAllLines(s) === all, none: GC.gcAllLines({ edges: [1], restEdges: [] }) }));""",
    )
    assert got == {"all": [1, 2, 3], "kept": True, "none": [1]}


STATE = """
const nodes = Array.from({ length: 80 }, (_, i) => ({ id: i, category: 'C' + (i % 8), r: 8, x: (i % 10) * 200, y: Math.floor(i / 10) * 150 }));
const map = (k, more) => ({ size: 'full', layoutKind: 'force', userZoomed: true, fitCheck: 0, nodes, dims: { w: 1400, h: 900 }, transform: { k, x: 0, y: 0 }, selected: new Set(), ...more });
const fit = Math.min(1400 * 0.92 / 1800, 780 * 0.92 / 1050);
"""


def test_bubbles_come_only_when_the_person_zooms_out_of_a_resting_force_map() -> None:
    got = _node(
        "graph-canvas-bubbles.js",
        STATE
        + """
const want = (at, more) => GC.gcBubblesWanted(map(fit * at, more));
const out = { fitted: want(1), out: want(0.7), back: want(0.75, { bubbles: true }), near: want(0.85, { bubbles: true }), app: want(0.5, { userZoomed: false }),
  tree: want(0.5, { layoutKind: 'tree' }), picked: want(0.5, { selected: new Set([1]) }), few: want(0.5, { nodes: nodes.slice(0, 20) }), pane: want(0.5, { size: 'pane' }) };
graphPopupId = 3; out.card = want(0.5); graphPopupId = null; globalThis.on = false; out.off = want(0.5);
console.log(JSON.stringify(out));""",
    )
    assert {key for key, on in got.items() if on} == {"out", "back"}


def test_bubbles_stand_clear_of_each_other_inside_the_view_and_grow_with_their_notes() -> None:
    got = _node(
        "graph-canvas-bubbles.js",
        """
const box = { left: 0, right: 1400, top: 0, bottom: 780 };
const make = (n) => Array.from({ length: n }, (_, i) => ({ count: 5 + i * 4, x: 600 + i, y: 300 - i }));
const say = (g) => { let least = Infinity; g.forEach((a, i) => g.slice(i + 1).forEach((b) => { least = Math.min(least, Math.hypot(a.x - b.x, a.y - b.y) - a.r - b.r); }));
  return { least, inside: g.every((c) => c.x - c.r >= -1 && c.x + c.r <= 1401 && c.y - c.r >= -1 && c.y + c.r <= 781), grows: g.every((c, i) => !i || c.r >= g[i - 1].r) }; };
console.log(JSON.stringify([2, 7, 12, 20].map((n) => say(GC.gcBubblePlaces(make(n), box)))));""",
    )
    for placed in got:
        assert placed["least"] > 0 and placed["inside"] and placed["grows"]


def test_the_two_switches_are_stored_reset_and_explained() -> None:
    graph = (JS / "graph.js").read_text(encoding="utf-8")
    html = (ROOT / "frontend" / "surfaces" / "graph.html").read_text(encoding="utf-8")
    assert '"graph-lines": "main"' in graph and '"graph-bubbles": true' in graph
    assert re.search(r'<select id="graph-lines"', html) and 'id="graph-bubbles" checked' in html
    pages = (ROOT / "src" / "tessellate" / "ai" / "help_topics_pages.py").read_text(encoding="utf-8")
    assert "Main lines" in pages and "one bubble" in pages


def test_the_minimap_rests_while_every_note_is_in_view() -> None:
    mini = (JS / "graph-minimap.js").read_text(encoding="utf-8")
    assert "fx0 <= left + 1 && fy0 <= top + 1 && fx1 >= right - 1 && fy1 >= bottom - 1" in mini
