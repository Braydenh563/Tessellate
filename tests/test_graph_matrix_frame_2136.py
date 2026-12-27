"""Source text: the canvas's own calls into the Matrix need a browser; everything else runs in node. The Matrix names every row and column it has the height for, and says the pair pointed at.

L-graph-2136 first (a caption under the grid, a margin that holds a category's name and count), then the owner,
2026-12-26: "the matrix is a little hard to read visually". Every second note was named, each column was cut at 14
letters, and a margin of one size left a third of the map empty on its left. `graph-matrix.js` runs here in node with
a canvas that writes down what is painted on it.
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
const [W, H, N, CATS, POINT] = %s;
const nodes = Array.from({ length: N }, (_, i) => ({ id: i + 1, category: `Category ${i %% CATS}`, preview: `Note number ${i}` }));
const degree = new Map([[1, 1], [1 + CATS, 1]]), near = new Map([[1, new Set([1 + CATS])], [1 + CATS, new Set([1])]]);
const tree = window.gcLayouts.matrix.layout(nodes, W, H, { degree, near });
const m = tree.matrix, at = new Map(tree.nodes.map((n) => [n.id, n]));
const [a, b] = tree.frame;
const k = Math.min(1, (W - 40) / (b.x - a.x), (H - 40) / (b.y - a.y));
const s = { size: "full", dims: { w: W, h: H }, tree, transform: { k, x: 20 - a.x * k, y: 20 - a.y * k }, edges: [{ source: at.get(1), target: at.get(1 + CATS) }], colourOf: () => "c" };
const said = [];
const ctx = new Proxy({}, { get: (t, p) => (p === "fillText" ? (text) => said.push([text, t.fillStyle]) : p === "measureText" ? (text) => ({ width: text.length * 6 }) : p in t ? t[p] : () => {}), set: (t, p, v) => ((t[p] = v), true) });
const i = m.index?.get(1), j = m.index?.get(1 + CATS);
tree.front(ctx, s, k);
if (POINT) tree.pointAt(s, (j + 0.5) * m.cell, (i + 0.5) * m.cell);
said.length = 0;
tree.front(ctx, s, k);
const walk = [];
if (m.mode === "cells") for (const d of ["right", "down", "left"]) { const to = tree.step(s, m.notes[0], d); s.kb = to.node.id; walk.push(to.words); }
console.log(JSON.stringify({ said, k, mode: m.mode, px: m.px, pitch: (m.cell || 0) * k, x: s.transform.x, y: s.transform.y, extent: m.extent, walk, names: nodes.map((n) => n.preview) }));
"""


def run(n: int, cats: int, point: bool = False, w: int = W, h: int = H) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = STAGE + JS + RUN % json.dumps([w, h, n, cats, point])
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_every_row_and_every_column_has_its_name_whole_at_forty_notes():
    out = run(40, 5)
    said = [text for text, _ in out["said"]]
    for name in out["names"]:
        assert said.count(name) == 2, name  # its row and its column
    assert {f"Category {c}" for c in range(5)} <= set(said)
    assert "A square is a link" in said and "Same category" in said and "Two categories" in said


def test_the_names_have_the_room_they_measure_and_the_grid_the_rest():
    out = run(40, 5)
    assert out["pitch"] >= 9
    assert out["x"] >= out["px"]["L"] and out["y"] >= out["px"]["T"]  # names inside the map's edges
    #: the grid stays as tall as the map lets it be, whatever the names ask for
    assert out["extent"] * out["k"] > (H - 40) * 0.75


def test_too_many_notes_for_a_name_each_are_named_by_category():
    said = [text for text, _ in run(200, 5)["said"]]
    assert not [text for text in said if text.startswith("Note number")]
    assert {f"Category {c}" for c in range(5)} <= set(said)


def test_the_square_pointed_at_lights_its_two_names_and_says_the_pair():
    out = run(40, 5, point=True)
    lit = [text for text, colour in out["said"] if colour == "accent"]
    assert lit == ["Note number 0", "Note number 5", "Linked"]
    assert [text for text, _ in out["said"]][-3:] == ["Note number 0", "Note number 5", "Linked"]  # the plate


def test_the_arrow_keys_walk_the_squares_and_say_each_pair():
    right, down, left = run(40, 5)["walk"]
    assert right.endswith(": Linked.") and " and " in right
    assert down.endswith(": Not linked.") or down.endswith("row 2 of 40.")
    assert left
    render = (FRONT / "graph-render.js").read_text(encoding="utf-8")
    assert "if (graphStepSquare(current, directions[event.key])) return;" in render
    assert "gcTab.tree?.pairEdge?.(gcTab, current)" in render


def test_a_grouped_grid_says_why_and_how_many_links_a_square_holds():
    out = run(400, 5)
    said = [text for text, _ in out["said"]]
    assert out["mode"] == "groups"
    assert "Category 0 (80)" in said
    assert "400 notes are too many for a row each" in " ".join(said)


def test_the_canvas_asks_the_matrix_and_paints_its_squares_once():
    pointer = (FRONT / "graph-canvas-pointer.js").read_text(encoding="utf-8")
    assert pointer.count("gcPointedNote(x, y, s)") == 3  # the function, a move and a press
    assert "s.tree?.pointAt?.(s, NaN, NaN)" in pointer  # and leaving
    frame = (FRONT / "graph-canvas-frame.js").read_text(encoding="utf-8")
    assert "if (s.tree?.matrix) s.simScoreLabels = [];\n    else gcDrawEdges(f);" in frame
    assert "if (!s.tree?.matrix) gcDrawNebulae(ctx, s, inView);" in frame
