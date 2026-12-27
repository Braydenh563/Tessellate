"""Source text: the canvas's own calls into the Matrix need a browser; everything else runs in node. The Matrix names every row and column it has the height for, and says the pair pointed at.

L-graph-2136 first (a caption under the grid, a margin that holds a category's name and count), then the owner,
2026-12-26: "the matrix is a little hard to read visually". Every second note was named, each column was cut at 14
letters, and a margin of one size left a third of the map empty on its left. Then L-graph-10100: the names were 9 px
at 1366. The grid opens at a size its names are read at, its rows scroll under them, and the map says what it is on its
own face. `graph-matrix.js` runs here in node with a canvas that writes down what is painted on it and how large.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path("frontend/js/graph-matrix.js").read_text(encoding="utf-8")
FRONT = Path("frontend/js")
W, H = 1348, 620

STAGE = """
globalThis.window = globalThis;
const kit = { s: { gcTokens: { ink: "ink", muted: "muted", accent: "accent", card: "card", font: "f" } } };
window.GraphCanvasKit = kit;
kit.gcLabelWidth = (text, px) => text.length * px * 0.5;
kit.gcFitInsets = () => ({ left: 0, top: 0, right: 0, bottom: 0 });
kit.gcKeyboardId = (s) => s.kb ?? null;
kit.gcHighlight = () => ({ active: false });
globalThis.nounCount = (n, noun) => `${n} ${noun}${n === 1 ? "" : "s"}`;
"""

RUN = """
const [W, H, N, CATS, POINT, WHOLE] = %s;
const nodes = Array.from({ length: N }, (_, i) => ({ id: i + 1, category: `Category ${i %% CATS}`, title: `Note number ${i}`, preview: `Note numb${i}` }));
const degree = new Map([[1, 1], [1 + CATS, 1]]), near = new Map([[1, new Set([1 + CATS])], [1 + CATS, new Set([1])]]);
const tree = window.gcLayouts.matrix.layout(nodes, W, H, { degree, near });
const m = tree.matrix, at = new Map(tree.nodes.map((n) => [n.id, n]));
const s = { size: "full", dims: { w: W, h: H }, tree, transform: { k: 1, x: 0, y: 0 }, fitWhole: WHOLE, edges: [{ source: at.get(1), target: at.get(1 + CATS) }], colourOf: () => "c" };
s.svg = { interrupt: () => s.svg, call: (by, dx, dy) => by(dx, dy) };
s.zoom = { translateBy: (dx, dy) => { s.transform.x += dx * s.transform.k; s.transform.y += dy * s.transform.k; } };
const open = tree.camera(s);
s.transform = { k: open.k, x: open.x, y: open.y };
m.face = null;
const k = open.k;
const said = [], sizes = [], scales = [];
let scale = k;
const own = {
  fillText: (text) => (said.push([text, ctx.fillStyle]), sizes.push(+(parseFloat(ctx.font.split(" ")[1]) * scale).toFixed(2))),
  measureText: (text) => ({ width: text.length * 6 }),
  save: () => scales.push(scale),
  restore: () => (scale = scales.pop()),
  scale: (by) => (scale *= by),
};
const ctx = new Proxy({}, { get: (t, p) => own[p] || (p in t ? t[p] : () => {}), set: (t, p, v) => ((t[p] = v), true) });
const draw = () => ((said.length = sizes.length = 0), tree.paint(ctx, s, k), tree.front(ctx, s, k));
const i = m.index?.get(1), j = m.index?.get(1 + CATS);
draw();
const first = { ...s.transform }, saidFirst = said.map(([text]) => text);
if (POINT) tree.pointAt(s, (j + 0.5) * m.cell, (i + 0.5) * m.cell);
draw();
const out = { said: [...said], least: Math.min(...sizes) };
const walk = [];
if (m.mode === "cells") for (const [d, by] of [["right"], ["down"], ["left"], ["down", 10], ["down", Infinity], ["up", Infinity]]) { const to = tree.step(s, m.notes[m.index.get(s.kb ?? m.notes[0].id)], d, by); s.kb = to.node.id; walk.push(to.words); }
tree.scroll(s, 0, 1e6);
draw();
const last = { ...s.transform, said: said.map(([text]) => text), foot: s.transform.y + m.extent * k };
tree.scroll(s, 0, -1e6);
const opens = m.mode === "groups" && [...tree.opens(s, (m.blocks[1].from + m.blocks[1].to) / 2, (m.blocks[0].from + m.blocks[0].to) / 2)];
console.log(JSON.stringify({ ...out, saidFirst, k, mode: m.mode, head: m.head, pitch: (m.cell || 0) * k, first, last, back: s.transform, opens, extent: m.extent, walk, names: nodes.map((n) => n.title) }));
"""


def run(n: int, cats: int, point: bool = False, w: int = W, h: int = H, whole: bool = False) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = STAGE + JS + RUN % json.dumps([w, h, n, cats, point, whole])
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_every_name_is_read_at_forty_notes_with_its_whole_title():
    out = run(40, 5)
    for name in out["names"]:
        assert out["saidFirst"].count(name) == 1 or out["saidFirst"].count(name) == 2, name  # its column, and its row in view
        assert out["last"]["said"].count(name) >= 1, name
        assert (out["saidFirst"] + out["last"]["said"]).count(name) >= 3, name  # its row too, before or after the scroll
    assert {f"Category {c}" for c in range(5)} <= set(out["saidFirst"])


@pytest.mark.parametrize("w,h", [(1348, 620), (1900, 930), (380, 640)])
@pytest.mark.parametrize("n,cats,point", [(40, 5, False), (40, 5, True), (200, 5, False), (500, 12, False)])
def test_no_word_on_the_map_is_under_the_smallest_text_of_the_app(w, h, n, cats, point):
    #: The names were 9 px at 1366 (L-graph-10100); 12 is `--text-sm`.
    assert run(n, cats, point, w, h)["least"] >= 12
    assert run(n, cats, point, w, h, whole=True)["least"] >= 12


def test_the_map_says_what_it_shows_and_what_to_do():
    said = " ".join(run(40, 5)["saidFirst"])
    assert "the note on its row and the note above it are linked" in said
    assert "Point at a square to read both names" in said and "Scroll for more rows" in said
    assert "Linked, one category" in said and "Linked, two categories" in said
    #: Nothing to scroll to: it says how the names come back instead.
    whole = " ".join(run(200, 5, whole=True)["saidFirst"])
    assert "Scroll for more rows" not in whole and "Ctrl and scroll to zoom in for every name" in whole


def test_the_rows_scroll_from_the_first_to_the_last_under_the_names():
    out = run(200, 5)
    assert out["pitch"] >= 15
    assert out["first"]["y"] >= out["head"]["T"] and out["first"]["x"] >= out["head"]["names"]["L"]
    assert out["last"]["y"] < out["first"]["y"]
    assert H - 60 < out["last"]["foot"] <= H  # the last row stands at the foot, and no further
    assert out["back"] == out["first"]
    assert out["last"]["k"] == out["k"]


def test_fit_to_screen_shows_the_whole_grid():
    out = run(200, 5, whole=True)
    assert out["first"]["y"] + out["extent"] * out["k"] <= H
    assert not [text for text in out["saidFirst"] if text.startswith("Note number")]  # too close for a name each
    assert {f"Category {c}" for c in range(5)} <= set(out["saidFirst"])


def test_the_square_pointed_at_lights_its_two_names_and_says_the_pair():
    out = run(40, 5, point=True)
    lit = [text for text, colour in out["said"] if colour == "accent"]
    assert lit == ["Note number 0", "Note number 5", "Linked"]
    assert [text for text, _ in out["said"]][-3:] == ["Note number 0", "Note number 5", "Linked"]  # the plate


def test_the_arrow_keys_walk_the_squares_and_say_each_pair():
    right, down, left, page, end, home = run(40, 5)["walk"]
    assert right.endswith(": Linked.") and " and " in right
    assert down.endswith(": Not linked.") or down.endswith("row 2 of 40.")
    assert left
    assert "row 12 of 40" in page or " and " in page
    assert len({page, end, home}) == 3
    render = (FRONT / "graph-render.js").read_text(encoding="utf-8")
    assert "if (graphStepSquare(current, directions[event.key])) return;" in render
    assert "gcTab.tree?.pairEdge?.(gcTab, current)" in render


def test_a_grouped_grid_says_why_and_how_many_links_a_square_holds():
    out = run(400, 5)
    said = [text for text, _ in out["said"]]
    assert out["mode"] == "groups"
    assert "Category 0 (80)" in said
    assert "how many links join two categories" in " ".join(said)
    assert "400 notes are too many" in " ".join(said)


def test_pressing_a_square_of_a_grouped_grid_asks_for_its_two_categories():
    assert sorted(run(400, 5)["opens"]) == ["Category 0", "Category 1"]


def test_the_canvas_asks_the_matrix_and_paints_its_squares_once():
    pointer = (FRONT / "graph-canvas-pointer.js").read_text(encoding="utf-8")
    assert pointer.count("gcPointedNote(x, y, s)") == 3  # the function, a move and a press
    assert "s.tree?.pointAt?.(s, NaN, NaN)" in pointer  # and leaving
    frame = (FRONT / "graph-canvas-frame.js").read_text(encoding="utf-8")
    assert "if (s.tree?.matrix) s.simScoreLabels = [];\n    else gcDrawEdges(f);" in frame
    assert "if (!s.tree?.matrix) gcDrawNebulae(ctx, s, inView);" in frame
