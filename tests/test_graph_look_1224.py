"""Source text: a canvas has no elements to ask, so the drawing pieces run under node on a recording context (the owner,
2026-12-24: "what's with those yellow circles", "cluster glow is hard to see on glass", "can the graph aesthetic be improved")."""

from __future__ import annotations

import json
import re

import pytest

from tests._js_run import function, run


def _piece(name: str, *functions: str) -> str:
    return "\n".join(function(name, fn) for fn in functions)


INSETS = """
const calls = [];
const ctx = { beginPath() {}, fill() { calls.push(["fill", this.globalAlpha]); }, closePath() {}, moveTo() {}, lineTo() { calls.push("point"); },
  arc(x, y, r) { calls.push(["arc", Math.round(r * 100) / 100]); } };
const GC = { s: { gcTokens: { card: "#123" } } };
const GC_KIND_DASH = { document: [3, 3] };
const gcDotR = () => 10;
const gcTess = { outline: (s, node) => node.tile };
const draw = (node, layoutKind = "force") => {
  calls.length = 0;
  gcDrawInsets({ s: { layoutKind }, ctx, k: 1, litAlpha: () => 1 }, [{ node: { x: 0, y: 0, ...node }, ringFade: 0.5 }]);
  return JSON.parse(JSON.stringify(calls));
};
"""


def test_a_favourite_is_a_star_cut_out_of_its_dot_and_a_held_note_a_pinhole():
    got = run(
        _piece("graph-canvas-frame-more.js", "gcDrawInsets", "gcStarPath"),
        INSETS,
        """
return { star: draw({ pinned: true }), held: draw({ fx: 4 }), heldInATree: draw({ fx: 4 }, "tree"),
  kind: draw({ type: "document" }), plain: draw({}), tile: draw({ pinned: true, tile: true }) };""",
    )
    assert got["star"].count("point") == 9 and got["star"][-1] == ["fill", 0.5], "fades with its dot"
    assert got["held"] == [["arc", 3], ["fill", 0.5]]
    assert got["kind"] == [["arc", 5.2], ["fill", 0.5]]
    assert got["heldInATree"] == got["plain"] == got["tile"] == []


def test_no_gold_ring_is_drawn():
    rings = _piece("graph-canvas-frame-more.js", "gcDrawRings")
    assert "gcDrawInsets(f, ringed)" in rings
    assert not re.search(r"gcTokens\.(star|gold|warn)", rings)


def test_a_line_between_two_categories_runs_from_one_colour_to_the_other():
    got = run(
        _piece("graph-canvas-frame.js", "gcStrokeBlends"),
        """
const stops = [];
const ctx = { setLineDash() {}, beginPath() {}, stroke() { stops.push("stroke"); }, createLinearGradient: (...at) => { stops.push(at); return { addColorStop: (...stop) => stops.push(stop) }; } };
const gcLineInk = (s, colour) => ({ colour, floor: 0.2 });
const gcSetStroke = (c, s, w, k, alpha) => stops.push(["alpha", alpha]);
const gcEdgePath = () => {}; const gcTreePath = () => {}; const gcBowScratch = {};
""",
        """
gcStrokeBlends({ s: {}, ctx, k: 1, over: false, curvedLinks: true }, [{ edge: {}, a: { x: 0, y: 1, colour: "red" }, b: { x: 9, y: 2, colour: "blue" }, style: { alpha: 0.5, width: 1 }, level: 10 }], 1);
return stops;""",
    )
    assert got == [[0, 1, 9, 2], [0.25, "red"], [0.75, "blue"], ["alpha", 0.5], "stroke"]


@pytest.mark.parametrize(
    ("links", "groups"),
    [
        #: Two linked groups of one colour glow apart, and the loose note of that colour lights nothing between them.
        ([(0, 1), (1, 2), (3, 4), (4, 5)], [[0, 1, 2], [3, 4, 5], [6]]),
        #: Nothing of that colour linked in threes: one wash for all of it.
        ([(0, 1)], [[0, 1, 2, 3, 4, 5, 6]]),
    ],
)
def test_a_glow_belongs_to_linked_notes_of_one_colour(links, groups):
    got = run(
        _piece("graph-canvas-regions.js", "gcClumps"),
        "",
        f"""
const nodes = Array.from({{ length: 7 }}, (_, id) => ({{ id, colour: "red" }}));
const s = {{ epoch: 1, nodes, edges: {json.dumps(links)}.map(([a, b]) => ({{ source: nodes[a], target: nodes[b] }})) }};
const of = gcClumps(s);
const groups = new Map();
for (const node of nodes) {{ const key = of.get(node.id); groups.set(key, [...(groups.get(key) || []), node.id]); }}
return {{ groups: [...groups.values()], loose: of.get(6) }};""",
    )
    assert sorted(got["groups"]) == groups
    if len(groups) > 1:
        assert got["loose"] is False, "a loose note draws no glow"
