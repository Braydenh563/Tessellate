"""Source text: a render hands the map its tree, nodes and lines together (L-graph-6551).

A layout picked while the force map was still moving had `s.tree` set two yields before `s.nodes` and `s.edges`,
so a frame between them gave the tree's `miniPath` the force map's lines: "MNaN,NaNCNaN,NaN" in the minimap.
Needs a browser to show; forced there by painting the minimap at every yield (1 NaN write before, 0 after,
3,000 notes, Force to Radial)."""
import re

from tests._app_js import with_pieces

RENDER = with_pieces("graph-canvas-render.js")


def test_the_tree_is_handed_over_with_its_nodes_and_lines() -> None:
    body = RENDER[RENDER.index("async function renderGraphCanvas(") :]
    body = body[: body.index("s.quadtreeDirty = true;")]
    assert re.findall(r"\bs\.tree = [^;]+;", body) == ["s.tree = tree;"]
    swap = body[body.index("s.tree = tree;") - 200 :]
    assert "s.nodes = nodes;" in swap and "s.edges = lines.main;" in swap
    assert "await" not in swap, "no task may run between the tree and its lines"
    assert body.rindex("await ") < body.index("s.tree = tree;")
