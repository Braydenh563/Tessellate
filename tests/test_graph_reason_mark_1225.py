"""A line with a reason carries a small diamond (the owner, 2026-12-25: "because of the colour on links in the graph
now, I cant tell if links do or dont have a reason"). The drawing is run in node over a canvas that writes down what
it is told; how it looks was looked at in both themes."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SOURCE = frontend_text("graph-canvas-frame.js")

SCRIPT = """
%s
const gcBowScratch = {}, gcBowPoint = () => ({ x: 50, y: 40 });
const gcTokens = { card: "card", ink: "ink" };
globalThis.Path2D = class { constructor() { this.at = []; } moveTo(x, y) { this.at.push([x, y]); } lineTo() {} closePath() {} };
const node = (x, y) => ({ x, y });
const run = (edges, k, tree = null, curvedLinks = false) => {
  const drawn = [];
  const ctx = { setLineDash() {}, stroke() {}, fill(path) { drawn.push([this.globalAlpha, this.fillStyle, path.at]); } };
  gcMarkReasons({ s: { tree }, ctx, k, curvedLinks }, edges.flat());
  return drawn;
};
const why = (a, b, level = 10) => [{ source: a, target: b, _reasoned: true }, level];
const long = why(node(0, 0), node(100, 0));
process.stdout.write(JSON.stringify({
  one: run([long], 1), bow: run([long], 1, null, true), zoomed: run([long], 2),
  plain: run([[{ source: node(0, 0), target: node(100, 0), _reasoned: false }, 10]], 1),
  short: run([why(node(0, 0), node(20, 0))], 1), away: run([why(node(0, 0), node(100, 0), 0)], 1),
  faded: run([long, why(node(0, 50), node(100, 50), 2)], 1), boxes: run([long], 1, { box: true }),
}));
"""


@pytest.fixture(scope="module")
def drawn() -> dict:
    if not shutil.which("node"):
        pytest.skip("needs node")
    piece = SOURCE[SOURCE.index("const GC_REASON_PX") : SOURCE.index("function gcDrawEdges(")]
    run = subprocess.run(["node", "-e", SCRIPT % piece], capture_output=True, text=True, timeout=30, check=False)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_reasoned_line_is_marked_in_the_middle_in_ink(drawn):
    [[alpha, ink, [[x, y]]]] = drawn["one"]
    assert (alpha, ink, x, y) == (1, "ink", 50, -4.5)
    #: The same size on screen at any zoom, and on the bow of a bowed line, not on the straight between its ends.
    assert drawn["zoomed"][0][2] == [[50, -2.25]]
    assert drawn["bow"][0][2] == [[50, 15.5]]


def test_a_plain_a_short_and_an_unseen_line_are_not(drawn):
    assert drawn["plain"] == drawn["short"] == drawn["away"] == drawn["boxes"] == []


def test_the_mark_fades_with_its_line(drawn):
    assert sorted(row[0] for row in drawn["faded"]) == [0.2, 1]


def test_the_key_says_what_it_is():
    key = frontend_text("graph-canvas-key.js")
    assert "A small diamond on one says it has a reason" in key
