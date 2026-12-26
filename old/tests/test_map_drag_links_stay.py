"""L-mindmap-31: the links inside a branch that is most of the board ride one translate, not one each.

A branch drag carrying 300 link sketches cost about twice the plain drag's worst task
(tests-e2e/specs/map-budgets.spec.js, 4x CPU, 200 topics: 16.2 against 30ms). A CDP trace put the
gap in the pick-up: a `transform` written on each link's group restyled 327 elements (3 to 4.7ms),
and gathering each link's path for a rigid move the drag layer then threw away (4ms). Moving the
links into one group re-attached them, which cost more (8ms). So a staying branch's links ride the
zoom group's own translate (it has none: the zoom is CSS on its SVG), the few other children of that
group are held still by the opposite `translate`, and only the drop writes each held link's own.
Run with the layer's own functions in a node `vm` over the fake DOM of
`test_lag_layout_reads_map_drag.py`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text
from tests._things import in_context
from tests.test_lag_layout_reads_map_drag import FAKE_DOM, HARNESS, MAP_FILES

#: A trunk (1) outside the drag, the grabbed topic (2) and 39 topics under it. Forty links join
#: topics of the branch, one joins the branch to the trunk; a shapes group shares the zoom group.
SCENE = r"""
zoom.id = "wb-zoom-group";
const topic = (id, parent_id, x, y) => ({ id, parent_id, kind: "topic", x, y, width: 100, height: 40, data: {} });
const items = new Map([[1, topic(1, null, 0, 0)], [2, topic(2, 1, 200, 0)]]);
for (let i = 3; i <= 41; i++) items.set(i, topic(i, i <= 8 ? 2 : i - 6, 200 + 100 * Math.ceil((i - 2) / 6), 40 * i));
const nodeEl = new Map();
for (const [id] of items) { const el = htmlLayer.appendChild(new El("div", "topic-" + id)); el.dataset.id = String(id); el.setAttribute("class", "wb-object wb-object-topic"); nodeEl.set(id, el); }
const shapes = zoom.appendChild(new El("g", "shapes-group"));
const link = (id, a, b) => {
  const el = zoom.appendChild(new El("g", "link-" + id));
  return { sketch: { id }, parsed: { sourceId: a, sourceKind: "object", targetId: b, targetKind: "object" }, el };
};
const inner = [];
for (let i = 0; i < 40; i++) inner.push(link(100 + i, 3 + (i % 39), 3 + ((i * 7 + 5) % 39)));
const outLink = link(99, 1, 30);
const d = items.get(2);
d._mapEdges = [];
d._linkedSketches = [];
const origin = new Map();
for (const [id, o] of items) {
  if (id === 1 || id === 2) continue;
  const linked = inner.filter((p) => p.parsed.sourceId === id || p.parsed.targetId === id);
  if (id === 30) linked.push(outLink);
  origin.set(`object:${id}`, { kind: "object", id, item: o, x: o.x, y: o.y, el: nodeEl.get(id), mapEdges: [], linked, movedLinks: linked.slice() });
}
origin.branchOf = 2;
const calls = [];
wbMapNodeSizeCache = new Map();
window.wbUpdateMapEdges = () => {};
window.wbUpdateLinkedSketches = (id, pairs) => { calls.push(pairs.map((p) => p.sketch.id)); };
window.wbItemTransform = (o) => `translate(${o.x}px, ${o.y}px)`;
window.d3 = { zoomTransform: () => ({ k: 2 }) };
"""

CASE = r"""
wbMapDragLayer.open(origin, d, nodeEl.get(2));
const layer = origin.layer;
writes.length = 0;
for (let i = 1; i <= 3; i++) wbMapDragLayer.move(layer, i * 10, i * 5);
const moveWrites = writes.slice();
const moved = [...origin.values()].flatMap((e) => e.movedLinks.map((p) => p.sketch.id));
writes.length = 0;
wbMapDragLayer.close(origin);
const drawn = new Set(calls.flat());
__out({ stay: Boolean(layer.stay), moveWrites, moved,
  zoomAfter: zoom.getAttribute("transform"), shapesAfter: shapes.style.translate, outAfter: outLink.el.style.translate,
  inner: inner.map((p) => [p.sketch.id, p.el.getAttribute("transform"), drawn.has(p.sketch.id), p.el.parentNode === zoom]),
  order: zoom.children.map((el) => el.name) });
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_staying_branch_moves_its_links_with_one_write(tmp_path: Path) -> None:
    files = {"dom.js": FAKE_DOM, "case.js": SCENE + CASE, "h.js": in_context(HARNESS)}
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    out = subprocess.run(
        ["node", str(tmp_path / "h.js"), str(tmp_path / "dom.js"), MAP_FILES, str(tmp_path / "case.js")],
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert out.returncode == 0, out.stderr[-3000:]
    got = json.loads(out.stdout)
    assert got["stay"]
    # A step writes nothing on a carried link: the zoom group takes the drag, and what it holds
    # besides the carried links and the edge group (a shapes group, a link across the edge) the opposite.
    assert not [w for w in got["moveWrites"] if w[0].startswith("link-1")], got["moveWrites"][:8]
    step = {tuple(w) for w in got["moveWrites"][-6:]}
    assert ("zoom-group", "transform", "translate(30 15)") in step, got["moveWrites"][-6:]
    assert ("shapes-group", "style.translate", "-30px -15px") in step and ("link-99", "style.translate", "-30px -15px") in step
    assert not [w for w in got["moveWrites"] if w[0] == "edge-group"], "the zoom group carries the edges"
    # Only the link across the branch's edge is drawn per step.
    assert got["moved"] == [99], got["moved"]
    # Let go: the zoom group and the held-still children untranslated, every carried link in its
    # place and either holding the drop's delta on its own group or drawn.
    assert got["zoomAfter"] is None and got["shapesAfter"] == "" and got["outAfter"] == ""
    assert all(at_home and (tf == "translate(30 15)" or (tf is None and drawn)) for _, tf, drawn, at_home in got["inner"]), got["inner"][:4]
    assert got["order"][:3] == ["edge-group", "shapes-group", "link-100"]


def test_a_branch_capture_leaves_its_inside_links_to_the_layer() -> None:
    """The capture does not look up each inside link's path when the drag layer will carry it."""
    capture = frontend_text("whiteboard-stacking.js")
    capture = capture[capture.index("function wbCaptureBulkMoveOrigin(") :]
    assert "{ carried = false } = {}" in capture.split("\n", 1)[0]
    rigid = capture[capture.index("const rigidLink = (pair) => {") : capture.index("linkGroups ||=")]
    assert "if (carried) return false;" in rigid
    drag = frontend_text("whiteboard-map-drag.js")
    assert "wbCaptureBulkMoveOrigin(null, keys, { carried: true })" in drag
    assert "if (entry.movedLinks) entry.movedLinks = sort(entry.movedLinks, false);" in drag
