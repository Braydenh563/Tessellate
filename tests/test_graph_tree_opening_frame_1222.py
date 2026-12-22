"""Source text: what a canvas frame costs cannot be asserted in node; what makes it cheap can, and the step lines run here.

L-graph-2702: a Tree of 2,000 notes opens closer in than it did (0.5, not 0.35), with 187 dots and 119 names in view
for 69 and 1, and its opening frame cost 11.5 ms for 7.4. It now draws the same picture for less."""

import json
import re
import subprocess

from tests._js_scope import canvas_text
from tests.test_graph_tree_wrap_l100 import JS, NODE, ROOT, needs_node

RUN = """
function steps(size, replies, W, H) {
  const root = { id: 'root', kids: [{ id: 'cat', kids: [] }] };
  for (let i = 0; i < size; i++) root.kids[0].kids.push({ id: 'n' + i, kids: i < replies ? [{ id: 'r' + i, kids: [] }] : [] });
  const laid = d3.hierarchy(root, (d) => d.kids);
  gcLayouts.treeWrap.layout(laid, W, H, 34, 235);
  laid.each((p) => { p.data.x = p.y; p.data.y = p.x; });
  const edges = [];
  laid.each((p) => p.parent && edges.push({ source: p.parent.data, target: p.data, kind: 'filing', route: p.route }));
  const say = (list) => list.map((e) => ({ to: e.target.id, from: e.source.id, d: gcLayouts.treeWrap.path(e) }));
  return { whole: say(edges), steps: say(gcLayouts.treeWrap.trunks(edges)), edges: edges.length };
}
"""


def _run(size, replies=0, width=1440, height=900):
    script = "\n".join(
        [
            "globalThis.window = globalThis; window.gcLayouts = {};",
            f"globalThis.d3 = require({json.dumps(str(ROOT / 'frontend/vendor/d3.v7.min.js'))});",
            (JS / "graph-tree-wrap.js").read_text(encoding="utf-8"),
            RUN,
            f"console.log(JSON.stringify(steps({size}, {replies}, {width}, {height})));",
        ]
    )
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


def _covered(lines):
    """The ground the lines cover, in whole units: every point of every straight run and corner."""
    seen = set()
    for line in lines:
        at = None
        for command, numbers in re.findall(r"([MLQC])([^MLQC]+)", line["d"]):
            xy = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", numbers)]
            to = (xy[-2], xy[-1])
            if command == "L":
                long = max(abs(to[0] - at[0]), abs(to[1] - at[1]))
                for i in range(int(long) + 1):
                    t = i / max(long, 1)
                    seen.add((round(at[0] + (to[0] - at[0]) * t), round(at[1] + (to[1] - at[1]) * t)))
            at = to
    return seen


@needs_node
def test_the_steps_cover_the_whole_lines_ground_with_no_gap():
    for size, replies in [(1, 0), (2, 0), (9, 2), (40, 0), (140, 5)]:
        out = _run(size, replies)
        assert len(out["steps"]) == out["edges"]
        whole, steps = _covered(out["whole"]), _covered(out["steps"])
        near = {(x + dx, y + dy) for x, y in steps for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        #: A corner is a curve, so its own few units are not counted; a gap in a trunk is longer than that.
        lost = whole - near
        assert len(lost) <= 8 * out["edges"] and not _runs(lost, 9), (size, replies, sorted(lost)[:12])


def _runs(points, long):
    """A straight stretch of `long` missing points, upright or level."""
    return any(
        all((x + dx * i, y + dy * i) in points for i in range(long)) for x, y in points for dx, dy in ((1, 0), (0, 1))
    )


@needs_node
def test_a_category_of_many_is_not_stroked_once_a_note_down_one_trunk():
    out = _run(140)

    def ink(lines):
        ends = [[tuple(map(float, p)) for p in re.findall(r"(-?[\d.]+),(-?[\d.]+)", line["d"])] for line in lines]
        return sum(abs(p[1] - q[1]) for line in ends for p, q in zip(line, line[1:]))

    assert ink(out["steps"]) < ink(out["whole"]) / 3


def test_the_steps_are_only_for_a_tree_at_rest():
    body = canvas_text().split("function gcEdgeList(", 1)[1].split("\n}\n", 1)[0]
    for held in ["over", "moving", "s.gliding", "hl.active", "hl.hovering", "s.timeCutoff != null"]:
        assert held in body
    assert 's.layoutKind !== "tree"' in body
    #: No drag to guard against: a computed layout refuses one, so a note is always in the row its step is drawn to.
    assert 'if (s.layoutKind !== "force") return null;' in canvas_text()


def test_no_note_is_made_a_prototype():
    """`Object.create(note)` turns the note into a slow object: the minimap did it to every one mid-glide, and each
    loop over the map took five to eight times as long from then on."""
    for name in ["graph-minimap.js", "graph-tree-wrap.js"]:
        code = re.sub(r"//.*", "", (JS / name).read_text(encoding="utf-8"))
        assert "Object.create(" not in code, name


def test_the_plates_of_one_strength_are_one_fill():
    body = canvas_text().split("function gcDrawPlates(", 1)[1].split("\n}\n", 1)[0]
    assert body.count("ctx.fill(") == 1
    assert body.index("ctx.fill(path)") > body.index("for (const [alpha, path] of batches)")
