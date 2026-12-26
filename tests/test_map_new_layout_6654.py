"""Source text: the two helpers are lifted out of the board file and run in node,
as the whole file needs a canvas. A new map grows both ways, a phone's to the right, and one the server built
is laid out the first time it is opened (L-mindmap-6654)."""

from __future__ import annotations

from tessellate.core.board_model import DEFAULT_MAP_LAYOUT
from tessellate.entry.board_tree import MAP_COL, MAP_ROW
import json
import subprocess
from pathlib import Path

TIDY = Path(__file__).resolve().parents[1] / "frontend" / "js" / "whiteboard-map-tidy.js"


def _functions(*names: str) -> str:
    source = TIDY.read_text(encoding="utf-8")
    out = []
    for name in names:
        start = source.rindex("\n", 0, source.index(f"function {name}(")) + 1
        out.append(source[start : source.index("\n};\n", start) + 4])
    return "\n".join(out)


def _ladder() -> str:
    source = TIDY.read_text(encoding="utf-8")
    start = source.index("wbMapTidyFresh.ladder = ")
    return source[start : source.index("\n", start)]


def test_the_server_default_grows_both_ways(client):
    """Every door that names no layout takes the one default."""
    assert DEFAULT_MAP_LAYOUT == "tree-both"
    made = client.post("/whiteboard/maps/from-text", json={"text": "# Plan\n## One\n## Two"})
    assert made.status_code == 201, made.text
    assert made.json()["layout"] == DEFAULT_MAP_LAYOUT


def test_a_phone_starts_to_the_right_and_an_unopened_map_is_told_apart():
    """Behaviour of the two helpers: the width picks the side, and only a root
    with two branches and nothing on its left reads as not laid out."""
    script = "const wbMapTidyFresh = {};" + _functions("wbNewMapLayout", "wbMapUnsided") + _ladder() + """
    globalThis.window = { innerWidth: 390 };
    globalThis.WB_MAP_PHONE_MAX_WIDTH = 600;
    globalThis.WB_MAP_KINDS = new Set(["topic"]);
    const t = (id, x, parent_id = null, y = 0, data = {}) => ({ id, x, y, parent_id, data, kind: "topic" });
    const unsided = (objects) => { globalThis.wbState = { objects }; return wbMapTidyFresh.unsided(); };
    const out = [wbMapTidyFresh.layout()];
    window.innerWidth = 1440;
    out.push(wbMapTidyFresh.layout(),
      unsided([t(1, 0), t(2, COL, 1, ROW), t(3, COL, 1, 2 * ROW)]),
      unsided([t(1, 0), t(2, COL, 1, ROW), t(3, -COL, 1)]),
      unsided([t(1, 0), t(2, COL, 1, ROW)]),
      // Laid out both ways, then its left branch binned: somebody's map, left as it is.
      unsided([t(1, 0), t(2, 214, 1, -61), t(3, 214, 1, 61)]),
      unsided([t(1, 0), t(2, COL, 1, ROW), t(3, COL, 1, 2 * ROW, { pinned: true })]),
      wbMapTidyFresh.ladder.col, wbMapTidyFresh.ladder.row);
    console.log(JSON.stringify(out));
    """
    script = f"const COL = {MAP_COL}, ROW = {MAP_ROW};" + script
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60)
    assert json.loads(done.stdout) == ["tree-right", "tree-both", True, False, False, False, False, MAP_COL, MAP_ROW]
