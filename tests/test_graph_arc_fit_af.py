"""The Arc layout is framed by everything it draws (lane AF, the owner 2026-12-13, recurring:
"arc view still doesnt fit properly"; Windows app, ~2000x1100, 42 notes, the row ran off the right
edge and the drawing sat in the bottom 60%).

Why the earlier fixes did not hold: L770 floored the zoom at a fixed 0.45 and L-graph-71 framed a
line whole only above 0.75 of that floor. A zoom is not a spacing: at Spread 100 the step is 116
world px, so a fit of 0.31 is 36 screen px between dots, readable, yet the floor lifted it to 0.45
and 13 of 51 nodes left the canvas (measured, 2000x1100). The floor is now a screen step, and the
arcs' heights are scaled so the tallest fits the height left over by the names under the line.

`arcFrame` is pure: run in node on synthetic rows and measured in screen pixels.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import with_pieces

GRAPH = with_pieces("graph.js")


def _fn(name: str) -> str:
    start = GRAPH.index(f"\nfunction {name}(") + 1
    return GRAPH[start : GRAPH.index("\n}\n", start) + 2]


def _consts() -> str:
    import re

    return "\n".join(re.search(rf"^const {n} = [^\n]*", GRAPH, re.M).group(0) for n in ("ARC_FIT",))


SCRIPT = (
    _consts()
    + "\n"
    + _fn("arcFrame")
    + r"""
// A row like `layoutHierarchy`'s: the root, then each category followed by its notes.
function row(notes, cats, step, vertical) {
  const nodes = [{ id: "root", depth: 0 }];
  const links = [];
  for (let c = 0; c < cats; c++) {
    const cat = { id: "c" + c, depth: 1 };
    nodes.push(cat);
    links.push({ source: nodes[0], target: cat });
    for (let i = 0; i < Math.floor(notes / cats) + (c < notes % cats ? 1 : 0); i++) {
      const note = { id: c + "-" + i, depth: 2 };
      nodes.push(note);
      links.push({ source: cat, target: note });
    }
  }
  nodes.forEach((n, i) => { n.x = vertical ? 0 : i * step; n.y = vertical ? i * step : 0; });
  return { nodes, links };
}
const out = {};
for (const [name, notes, cats, step, w, h, vertical] of [
  ["owner2000spread100", 42, 8, 116, 1982, 1001, false],
  ["owner2000", 42, 8, 58, 1982, 1001, false],
  ["fhd", 42, 8, 58, 1902, 981, false],
  ["laptop1366", 42, 8, 58, 1348, 669, false],
  ["wideShort", 42, 8, 58, 1900, 300, false],
  ["phone390", 42, 8, 58, 362, 698, true],
  ["tooLong", 400, 8, 58, 1024, 700, false],
  // L-graph-87: 1280x800 less the 190px left panel, Spread 80 and 100 (step 58 x 1.6 and x 2).
  ["laptop1280spread80", 42, 8, 93, 1072, 701, false],
  ["laptop1280spread100", 42, 8, 116, 1072, 701, false],
]) {
  const { nodes, links } = row(notes, cats, step, vertical);
  const f = arcFrame(nodes, links, w, h, vertical);
  const sx = (x) => f.tx + f.scale * x;
  const sy = (y) => f.ty + f.scale * y;
  const along = nodes.map((n) => (vertical ? sy(n.y) : sx(n.x)));
  const base = vertical ? sx(0) : sy(0);
  let rise = 0;
  links.forEach((l, i) => {
    const half = Math.abs(vertical ? l.target.y - l.source.y : l.target.x - l.source.x) / 2;
    rise = Math.max(rise, half * ARC_FIT.rise * f.riseBy * f.scale);
  });
  out[name] = {
    scale: f.scale,
    first: Math.min(...along),
    last: Math.max(...along),
    room: vertical ? h : w,
    across: vertical ? w : h,
    apex: base - rise,
    base,
    screenStep: f.scale * step,
    riseBy: f.riseBy,
  };
}
console.log(JSON.stringify(out));
"""
)


@pytest.fixture(scope="module")
def framed():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", SCRIPT], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


@pytest.mark.parametrize("name", ["owner2000spread100", "owner2000", "fhd", "laptop1366", "wideShort"])
def test_a_row_that_can_be_read_whole_is_drawn_whole(framed, name):
    f = framed[name]
    end = 40  # half the widest end name, centred under its dot, stays on the canvas
    assert f["first"] >= end and f["last"] <= f["room"] - end, f
    # The tallest arc stands inside the top; the names under the line stay above the bottom.
    assert f["apex"] >= 8 and f["base"] + 40 <= f["across"], f
    assert f["scale"] <= 1


@pytest.mark.parametrize("name", ["owner2000spread100", "owner2000", "fhd", "laptop1366"])
def test_arcs_and_names_fill_the_view_vertically_centred(framed, name):
    f = framed[name]
    top = f["apex"]
    bottom = f["across"] - f["base"]
    # Even margins either side of the drawing (arcs above, names under the line).
    assert abs(top - bottom) <= 0.25 * f["across"], f


def test_the_tallest_arc_is_flattened_to_fit_a_short_view_not_the_row_shrunk(framed):
    f = framed["wideShort"]
    assert f["riseBy"] < 1
    assert f["last"] - f["first"] >= 0.8 * f["room"], f


def test_the_owners_spread_no_longer_lifts_a_readable_fit_past_the_canvas(framed):
    f = framed["owner2000spread100"]
    assert f["screenStep"] >= 22 * 0.75, f
    assert f["last"] <= f["room"], f


def test_a_phone_runs_the_row_down_and_fits_it(framed):
    f = framed["phone390"]
    assert f["first"] >= 0 and f["last"] <= f["room"], f
    assert f["apex"] >= 0, f


def test_a_row_far_too_long_keeps_a_readable_spacing_and_is_centred(framed):
    f = framed["tooLong"]
    assert f["screenStep"] >= 22 - 1e-6, f  # L770: never smaller than a readable spacing
    assert abs((f["first"] + f["last"]) / 2 - f["room"] / 2) < 1, f


@pytest.mark.parametrize("case", ["laptop1280spread80", "laptop1280spread100"])
def test_a_1280_laptop_at_a_wide_spread_is_framed_whole(framed, case):
    """L-graph-87: at 1280x800, Spread 80 and 100 opened floored with the row cut (measured 5 of 51
    dots out, 110px past the right edge); a 17px step between dots is framed whole."""
    f = framed[case]
    assert f["first"] >= 0 and f["last"] <= f["room"], f
    assert f["screenStep"] >= 22 * 0.75, f
