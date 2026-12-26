"""L-mindmap-2190: a folded non-root topic keeps its line to its parent, and only its own subtree's lines go.

Runs the pure pieces (`wbMapHidden`, `wbMapVisibleEdges`) under node on a tree whose
"Grand 1" is folded: the export clones the drawn lines, so a line the visible-edge
walk drops would be missing from the PNG too. The ids are the blind test's shape:
root, a branch, Grand 1 (folded, two children), Grand 2 (open).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _fn(name: str) -> str:
    for js in ("whiteboard-map-dialogs.js", "whiteboard-map-edges.js"):
        m = re.search(rf"^function {name}\(.*?^\}}", frontend_text(js), re.S | re.M)
        if m:
            return m.group(0)
    raise AssertionError(name)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_folded_non_root_topic_keeps_its_parent_line():
    script = (
        _fn("wbMapHidden") + "\n" + _fn("wbMapVisibleEdges") + """
const mk = (id, parent, collapsed) => ({ id, parent_id: parent, data: collapsed ? { collapsed: true } : {} });
const nodes = [mk(1, null), mk(2, 1), mk(3, 2, true), mk(4, 3), mk(5, 3), mk(6, 2), mk(7, 6)];
const childrenOf = new Map();
for (const n of nodes) if (n.parent_id != null) childrenOf.set(n.parent_id, [...(childrenOf.get(n.parent_id) || []), n]);
const byId = new Map(nodes.map((n) => [n.id, n]));
const wbMapSubtree = (index, id) => { const out = []; const walk = (i) => { out.push(index.byId.get(i)); for (const c of index.childrenOf.get(i) || []) walk(c.id); }; walk(id); return out; };
const index = { nodes, childrenOf, byId };
process.stdout.write(JSON.stringify(wbMapVisibleEdges(index, wbMapHidden(index)).map((e) => e.key)));
"""
    )
    keys = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert keys == ["1:2", "2:3", "2:6", "6:7"], keys
