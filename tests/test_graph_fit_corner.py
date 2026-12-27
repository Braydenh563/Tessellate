"""A fit keeps notes out from under the minimap without moving the map off centre.

The owner, 2026-12-07, 2000x1180, 41 notes, minimap open at the top left: "the fit sits to the
right", nodes from x 360 to 1940 on a card from 12 to 1985. `gcFitInsets` took the minimap's box
as a whole left column (it cost less than a top band), so the fit centred in what was left.
Measured on the 41-note seed (a 262x184 minimap): dots 707 px from the left edge against 358 from
the right; after, dots and names 425 against 425, no dot under the minimap, the same as with the
minimap off. The minimap is now `insets.corner`, and `graphFitClear` moves the dots out from under
that rectangle only, by drawing the frame in about its centre or framing below the minimap's band.
"""

import json
import re
import shutil
import subprocess

import pytest
from tests._app_js import with_pieces
from tests._js_scope import canvas_text

CANVAS = canvas_text()
GRAPH = with_pieces("graph.js")


def _const(text: str, name: str) -> str:
    return re.search(rf"\nconst {name} = [^;]+;", text).group(0)


def _function(text: str, name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


def _node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


FIT = "\n".join(
    [
        _const(GRAPH, "GRAPH_FIT_MARGIN"),
        _const(GRAPH, "GRAPH_FIT_MAX_ZOOM"),
        _const(GRAPH, "GRAPH_FIT_FLOOR"),
        _const(GRAPH, "GRAPH_FIT_OVER_SHARE"),
        _function(GRAPH, "graphFitFrame"),
        _function(GRAPH, "graphFitClear"),
        """
const rad = () => 6;
const margins = (f, nodes, W) => {
  const xs = nodes.map((n) => f.x + n.x * f.k);
  return { left: Math.min(...xs) - 6 * f.k, right: W - Math.max(...xs) - 6 * f.k };
};
const under = (f, nodes, c) => nodes.filter((n) => {
  const x = f.x + n.x * f.k, y = f.y + n.y * f.k, r = 6 * f.k;
  return x + r > c.left && x - r < c.right && y + r > c.top && y - r < c.bottom;
}).length;
const out = {};
for (const [W, H] of [[1982, 1081], [1262, 701]]) {
  // A cloud wider than tall, a note in each corner, so a centred frame puts one under the minimap.
  const nodes = [[0, 0], [900, 0], [0, 500], [900, 500], [450, 250], [120, 60], [700, 400]].map(([x, y]) => ({ x, y }));
  const box = { minX: -6, maxX: 906, minY: -6, maxY: 506 };
  const corner = { left: 4, right: 274, top: 58, bottom: 250 };
  const insets = { top: 58, bottom: 56, left: 0, right: 0, corner };
  const over = { left: 20, right: 20, top: 20, bottom: 20 };
  const centred = graphFitFrame(box, W, H, insets, over);
  const fit = graphFitClear(centred, box, W, H, insets, over, nodes, rad);
  const column = graphFitFrame(box, W, H, { ...insets, left: corner.right }, over);
  // Away from the corner nothing changes: the same frame comes back.
  const clear = graphFitClear(centred, box, W, H, insets, over, nodes.map((n) => ({ x: n.x, y: n.y + 5000 })), rad);
  out[W] = { before: under(centred, nodes, corner), after: under(fit, nodes, corner), fit: margins(fit, nodes, W),
    column: margins(column, nodes, W), k: fit.k, kCentred: centred.k, same: graphFitClear(centred, box, W, H, { ...insets, corner: undefined }, over, nodes, rad) === centred,
    awaySame: clear === centred };
}
console.log(JSON.stringify(out));
""",
    ]
)


@pytest.fixture(scope="module")
def fitted():
    return _node(FIT)


@pytest.mark.parametrize("width", ["1982", "1262"])
def test_the_fit_keeps_dots_out_from_under_the_minimap_and_stays_centred(fitted, width):
    m = fitted[width]
    assert m["before"] > 0, m  # the case is real: a centred frame put a dot under it
    assert m["after"] == 0, m
    left, right = m["fit"]["left"], m["fit"]["right"]
    assert abs(left - right) <= 0.1 * max(left, right), m
    # The full-height column it replaces was the owner's report: uneven by far more than that.
    col = m["column"]
    assert abs(col["left"] - col["right"]) > 0.1 * max(col["left"], col["right"]), m
    assert 0.25 <= m["k"] <= m["kCentred"], m


@pytest.mark.parametrize("width", ["1982", "1262"])
def test_a_fit_with_nothing_under_the_minimap_is_left_alone(fitted, width):
    assert fitted[width]["same"] and fitted[width]["awaySame"], fitted[width]


def test_the_minimap_is_a_corner_for_the_force_fit_and_nothing_to_a_tree():
    insets = CANVAS[
        CANVAS.index("function gcFitInsets(") : CANVAS.index("function gcRefitForPanels(")
    ]
    assert 'if (!band && selector === "#graph-minimap")' in insets
    assert "insets.corner = {" in insets
    assert "graphFitClear(graphFitFrame(box, W, H, insets, over, floor)" in CANVAS
    assert (
        "else fit = graphFitClear(fit, box, width, height, insets, over, nodes, graphNodeRadius, floor, all);"
        in GRAPH
    )
    #: Changed 2026-12-26 (the owner: a Tree "is quite to the right"): a tree seen whole hides the minimap, so it keeps no band.
    assert "gcFitInsets(gcTab, true)" not in GRAPH


CENTRE = "\n".join(
    [
        _const(GRAPH, "GRAPH_FIT_MARGIN"),
        _const(GRAPH, "GRAPH_FIT_MAX_ZOOM"),
        _const(GRAPH, "GRAPH_FIT_FLOOR"),
        _const(GRAPH, "GRAPH_FIT_OVER_SHARE"),
        _function(GRAPH, "graphFitFrame"),
        """
// L-graph-55: a 147 px name on the left, 40 px on the right, at 1280x800 (free width 1262).
const out = [];
for (const [W, H, left, right] of [[1262, 701, 147, 40], [1982, 1081, 40, 147], [1262, 701, 20, 20], [1262, 701, 300, 300]]) {
  const box = { minX: 0, maxX: 900, minY: 0, maxY: 500 };
  const f = graphFitFrame(box, W, H, null, { left, right, top: 18, bottom: 18 });
  // Free space beside the dots AND names, on screen.
  out.push({ left: f.x + box.minX * f.k - left, right: W - (f.x + box.maxX * f.k + right) });
}
console.log(JSON.stringify(out));
""",
    ]
)


def test_the_fit_centres_dots_and_names_on_the_true_overhang_not_the_capped_one():
    # The cap (GRAPH_FIT_OVER_SHARE) bounds the zoom only; a name past it is clipped on both
    # sides by the same amount, so the free space either side of dots plus names is equal.
    for m in _node(CENTRE):
        assert abs(m["left"] - m["right"]) < 0.5, m
