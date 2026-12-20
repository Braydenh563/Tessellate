"""L-graph-61: a name's cut follows the free width beside it at the current zoom.

Measured before (deep audit 2026-12-12, 40 notes, 1440x900): every name was cut with an
ellipsis at 28 to 35 characters, still cut at k 3.66 with 23 notes in view and room beside
them, and at 390x844 every name was cut at 14 characters ("Cooking note 8…"). Now the old cut
is the floor and a name with room beside it (`gcLabelRooms`) keeps the whole name where it fits.
"""

import json
import re
import shutil
import subprocess

import pytest
from tests._js_scope import canvas_text

CANVAS = canvas_text()


def _function(name: str) -> str:
    found = re.search(rf"\nfunction {name}\(", CANVAS)
    assert found, f"{name} is not in the canvas renderer"
    start = found.start() + 1
    return CANVAS[start : CANVAS.index("\n}\n", start) + 2]


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


KIT = (
    "const GC_LABEL_FULL = 56, GC_LABEL_NARROW_CUT = 14, GC_LABEL_NARROW_W = 600, GC_LABEL_ALL_MAX = 150, GC_LABEL_ZOOM = 1.6;\n"
    "const gcKeyboardId = () => null; const gcTab = null;\n"
    "const gcDotR = (node) => node.r;\n"
    "const gcLabelWidth = (text, size) => String(text).length * size * 0.6;\n"
    "const clipText = (t, n) => (t.length > n ? t.slice(0, n - 1) + '…' : t);\n"
    "const GC_LABEL_SMALL_WORDS = new Set();\n"
)


def _names(width: int, k: float, gap: float) -> list:
    """Two notes side by side `gap` world units apart and a third far off, named at zoom k."""
    script = (
        KIT
        + _function("gcLabelCut")
        + _function("gcLabelTail")
        + "\n".join(_function(name) for name in ("gcLabelRoomCut", "gcLabelText", "gcLabelRooms"))
        + f"""
const title = "Cooking note 8: a weeknight stew with lentils and greens";
const a = {{ id: 1, preview: title, x: 0, y: 0, r: 6 }};
const b = {{ id: 2, preview: title.replace("8", "9"), x: {gap}, y: 0, r: 6 }};
const lone = {{ id: 3, preview: title.replace("8", "7"), x: 0, y: 400, r: 6 }};
const nodes = [a, b, lone];
const s = {{ tree: null, hoveredId: null, adj: new Map(), dims: {{ w: {width}, h: 844 }}, transform: {{ k: {k} }}, nodes, dupTitles: null }};
const f = {{ s, k: {k}, t: {{ k: {k}, x: {width} / 2, y: 0 }} }};
const rooms = gcLabelRooms(f, nodes, nodes);
console.log(JSON.stringify(nodes.map((node) => gcLabelText(node, s, rooms.get(node)))));
"""
    )
    return _run(script)


def test_a_name_with_room_beside_it_is_whole_on_the_desktop() -> None:
    close_a, close_b, lone = _names(1440, 3.66, 20)
    assert lone == "Cooking note 7: a weeknight stew with lentils and greens", lone
    # 20 world units apart at k 3.66 leaves 94 px beside the name: the old cut stays the floor.
    assert close_a.endswith("…") and 20 <= len(close_a) <= 27, close_a
    assert close_b.endswith("…") and 20 <= len(close_b) <= 27, close_b


def test_a_phone_name_with_room_is_longer_than_fourteen() -> None:
    close_a, _close_b, lone = _names(390, 1.2, 10)
    assert len(lone) > 20, lone
    assert len(close_a) <= 14, close_a


def test_the_label_items_pass_the_room_to_the_cut() -> None:
    items = _function("gcLabelItems")
    # L-graph-97: only the ranked head (`seatable`) becomes items, so only it is measured for room.
    assert "gcLabelRooms(f, seatable, drawn)" in items
    assert "gcLabelText(node, s, rooms && rooms.get(node))" in items
