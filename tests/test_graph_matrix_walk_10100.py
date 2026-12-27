"""Source text: the key, the router and the box's key handler need a browser; the walking of links runs in node.

What a first-time reader of the Matrix found (L-graph-10100, blind test of 2026-12-27): N went from a note to its first
link and on to that note's first link, so the others were never said; the browser's Back left the Graph from an opened
square; the note's card stood over the names.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _cut(name: str, start: str, end: str = "\n  }\n") -> str:
    text = (JS / name).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at : text.index(end, at) + len(end)]


def _run(script: str):
    return json.loads(subprocess.run(["node", "-e", script], check=True, capture_output=True, text=True).stdout)


def test_n_goes_through_every_link_of_the_note_it_started_on():
    got = _run(
        """
const nodes = new Map([1, 2, 3, 4].map((id) => [id, {id, preview: `Note ${id}`}])), graphNodeById = (id) => nodes.get(id);
const graphAdjacency = new Map([[1, new Set([2, 3, 4])], [2, new Set([1])], [3, new Set([1])], [4, new Set([1, 2])]]);
const gcTab = {}, on = [], said = [], announce = (t) => said.push(t);
let at = 1; const focusGraphNode = (node) => { at = node.id; on.push(at); };
"""
        + _cut("graph-render.js", "  function graphStepLink(current) {")
        + """
for (let i = 0; i < 4; i += 1) graphStepLink(nodes.get(at));
at = 4; graphStepLink.at.on = 0; graphStepLink(nodes.get(4));
console.log(JSON.stringify([on, said[1]]));"""
    )
    assert got == [[2, 3, 4, 2, 1], "Note 3. Link 2 of 3 of Note 1. Press Enter to open."]


def test_back_and_escape_leave_an_opened_square_for_the_categories_shown_before():
    got = _run(
        """
const graphHiddenCategories = new Set(["Old"]), gcTab = {nodes: ["A", "B", "C"].map((category) => ({category}))};
let drawn = 0; const renderGraph = () => (drawn += 1), announce = () => {};
"""
        + _cut("graph-canvas-legend.js", "  function gcShowOnly(kept) {")
        + _cut("graph-canvas-legend.js", "  function gcShowBack() {")
        + """
const out = [gcShowBack()];
gcShowOnly(Object.assign(new Set(["A"]), {pair: ["A", "A"]})); out.push([...graphHiddenCategories].sort());
out.push(gcShowBack(), [...graphHiddenCategories], gcShowBack(), drawn);
console.log(JSON.stringify(out));"""
    )
    assert got == [False, ["B", "C", "Old"], True, ["Old"], False, 2]
    assert "Boolean(GraphCanvasKit.gcShowBack?.())" in (JS / "router-overlays.js").read_text(encoding="utf-8")
    assert "GraphCanvasKit.gcShowBack()" in (JS / "graph-render.js").read_text(encoding="utf-8")


def test_a_notes_card_stands_in_the_grid_and_not_over_its_names():
    place = _cut("graph-canvas-card.js", "  function gcCardPlace(")
    at = "{sx: %d, sy: 300, r: 4, w: 270, h: 176, gap: 12, floor: 0, foot: 620, dims: {w: 1348, h: 620}%s}"
    for sx in (40, 330, 600):
        spot = _run(place + f"console.log(JSON.stringify(gcCardPlace({at % (sx, ', names: {L: 318, T: 265}')}, null, () => [])))")
        assert spot["left"] >= 330 and spot["top"] >= 265
    phone = _run(place + "console.log(JSON.stringify(gcCardPlace({sx: 200, sy: 300, r: 4, w: 270, h: 176, gap: 12, floor: 0, foot: 620, dims: {w: 370, h: 620}, names: {L: 200, T: 265}}, null, () => [])))")
    assert phone["left"] + 270 <= 370
