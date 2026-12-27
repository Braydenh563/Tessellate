"""A two-sided map's topic is repainted when it changes sides, not when it moves.

The paint key carried the topic's own x and its parent's, so any move of a
500-topic both-sides map repainted every topic and dropped its culling: mapperf
measured 160ms a render against 60ms, and a 112ms zoom frame against 21ms.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SCRIPT = """
%s
%s
const WB_MAP_KINDS = new Set(["topic"]), WB_MAP_NODE_W = 200;
const wbMapNodeSize = { hugs: () => false }, wbMapCache = { accentInk: "" };
const wbMapLabel = () => "", wbMapSubtree = () => [], wbMapLevelOf = () => "", wbMapNumberOf = () => "";
const wbMapTaskTally = () => new Map();
const key = (childX, parentX) => {
  const parent = { id: 1, x: parentX, width: 200 };
  const d = { id: 2, parent_id: 1, kind: "topic", x: childX, width: 200, data: {} };
  const index = { byId: new Map([[1, parent], [2, d]]), childrenOf: new Map() };
  return wbObjectPaintKey(d, { index, layout: "tree-both", theme: "light" });
};
console.log(JSON.stringify([key(300, 0), key(304, 4), key(-300, 0)]));
"""


def _function(name: str, source: str) -> str:
    start = source.index(f"function {name}(")
    indent = source.rindex("\n", 0, start)
    close = source[indent:start] + "}\n"
    return source[start : source.index(close, start) + len(close)]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_a_move_keeps_the_key_and_a_change_of_side_does_not() -> None:
    script = SCRIPT % (
        _function("wbMapMirrored", frontend_text("whiteboard-map-node.js")),
        _function("wbObjectPaintKey", frontend_text("whiteboard-drag.js")),
    )
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    right, moved, left = json.loads(ran.stdout)
    assert right == moved, "a move is a transform, not a repaint"
    assert right != left, "a topic that changes sides moves its spine"
