"""A line with a reason carries a dot while one of its notes is pointed at (the owner, 2026-12-25: "because of the
colour on links in the graph now, I cant tell if links do or dont have a reason"; 2026-12-26, of a diamond on every
one: "why are there random diamonds on links now? they look wierd and out of place"). The drawing is run in node over a canvas that writes down what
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
globalThis.Path2D = class { constructor() { this.at = []; } moveTo(x, y) { this.at.push([x, y]); } arc() {} };
const node = (x, y, id = 0) => ({ x, y, id });
const run = (edges, k, tree = null, curvedLinks = false, hl = { hovering: true }) => {
  const drawn = [];
  const ctx = { setLineDash() {}, stroke() {}, fill(path) { drawn.push([this.globalAlpha, this.fillStyle, path.at]); } };
  gcMarkReasons({ s: { tree, hoveredId: 0 }, ctx, k, curvedLinks, hl }, edges.flat());
  return drawn;
};
const why = (a, b, level = 10) => [{ source: a, target: b, _reasoned: true }, level];
const long = why(node(0, 0), node(100, 0));
process.stdout.write(JSON.stringify({
  one: run([long], 1), bow: run([long], 1, null, true), zoomed: run([long], 2),
  plain: run([[{ source: node(0, 0), target: node(100, 0), _reasoned: false }, 10]], 1),
  short: run([why(node(0, 0), node(20, 0))], 1), away: run([why(node(0, 0), node(100, 0), 0)], 1),
  faded: run([long, why(node(0, 50), node(100, 50), 2)], 1), boxes: run([long], 1, { box: true }),
  idle: run([long], 1, null, false, { hovering: false }), elsewhere: run([why(node(0, 0, 1), node(100, 0, 2))], 1),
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
    assert (alpha, ink, x, y) == (1, "ink", 53, 0)
    #: The same size on screen at any zoom, and on the bow of a bowed line, not on the straight between its ends.
    assert drawn["zoomed"][0][2] == [[51.5, 0]]
    assert drawn["bow"][0][2] == [[53, 20]]


def test_a_plain_a_short_and_an_unseen_line_are_not(drawn):
    assert drawn["plain"] == drawn["short"] == drawn["away"] == drawn["boxes"] == []


def test_the_mark_fades_with_its_line(drawn):
    assert sorted(row[0] for row in drawn["faded"]) == [0.2, 1]


def test_the_key_says_what_it_is():
    key = frontend_text("graph-canvas-key.js")
    assert "marked with a dot when you point at either of its notes" in key


def test_no_line_is_marked_until_its_note_is_pointed_at(drawn):
    assert drawn["idle"] == drawn["elsewhere"] == []
