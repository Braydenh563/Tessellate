"""Source text: the picker is run in node; the key and menu checks need a browser.

An arrow key on a map goes to the topic drawn that way.

Tester, 2026-12-26: from the centre topic Left, Up and Down did nothing, and on a
left-hand branch Left and Right were swapped. `wbMapNavigate.target` picks from the
boxes as drawn; this runs it in node on the layouts that failed.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

JS = frontend_text("whiteboard-map-edit.js")
ROOT = Path(__file__).resolve().parents[1]


def _picker() -> str:
    start = JS.index("wbMapNavigate.target = function")
    return "const wbMapNavigate = {};\n" + JS[start : JS.index("\n};\n", start) + 4]


def test_arrows_follow_the_drawing():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = _picker() + """
const box = (name, x, y) => ({ name, minX: x - 50, maxX: x + 50, minY: y - 20, maxY: y + 20 });
const centre = box("centre", 0, 0);
// Both sides: two branches each way, a child outside one on each.
const rightTop = box("rightTop", 220, -60), rightLow = box("rightLow", 220, 60);
const leftTop = box("leftTop", -220, -60), leftLow = box("leftLow", -220, 60);
const leftKid = box("leftKid", -440, -60);
const go = (from, kin, others, key) => wbMapNavigate.target(from, kin, others, key)?.name || "stays";
const trunk = [rightTop, rightLow, leftTop, leftLow];
console.log(["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].map((k) => go(centre, trunk, [leftKid], k)).join());
// A branch on the left: Right is its parent, Left its child, Down its sibling.
console.log(["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].map((k) => go(leftTop, [centre, leftKid, leftLow], trunk, k)).join());
// A tree growing down: Up is the parent, Left and Right the siblings.
const top = box("top", 0, 0), a = box("a", -120, 100), b = box("b", 120, 100);
console.log(["ArrowUp", "ArrowRight", "ArrowDown"].map((k) => go(a, [top, b], [], k)).join());
// No kin that way: the nearest cousin ahead, but not one far off to the side.
const cousin = box("cousin", 0, 100), away = box("away", 600, 40);
console.log(go(centre, [], [away, cousin], "ArrowDown") + "," + go(centre, [], [away], "ArrowDown"));
"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout.split()
    assert out == [
        "leftTop,rightTop,rightTop,rightLow",  # level pairs: the first child in order
        "leftKid,centre,stays,leftLow",
        "top,b,stays",
        "cousin,stays",
    ]


def test_the_branch_line_key_is_read_from_the_command_table():
    """One table says the chord: the sheets and the bar's tooltip read it, and the Guide matches it."""
    commands = frontend_text("whiteboard-commands.js")
    row = commands[commands.index('{ id: "branch-line"') :].split("\n", 1)[0]
    chord = re.search(r'keys: "([^"]+)"', row).group(1)
    assert 'surface: "map"' in row
    keys = frontend_text("whiteboard-keys.js")
    assert '"branch-line"' in keys[keys.index("const BOUND = [") :].split("];", 1)[0]
    assert '{ cmd: "branch-line" }' in frontend_text("whiteboard-help-sheet.js")
    assert 'WB_COMMAND_BY_ID.get("branch-line").keys' in frontend_text("whiteboard-map-strip.js")
    help_text = (ROOT / "src/tessellate/ai/help_topics_core_tail.py").read_text(encoding="utf-8")
    assert f"Branch line ({chord}) sets this line" in help_text


def test_a_menus_own_keys_are_not_the_boards():
    """Source text: the handler needs a live board and menu; the words are the guard itself.

    Right in the Branch line menu walked the map, which shut the menu."""
    menus = frontend_text("whiteboard-menus.js")
    listener = menus[menus.index("function wbInitMenusPart5(") :]
    guard = 'e.target?.closest?.("[role=menu]")) return;'
    assert guard in listener and listener.index(guard) < listener.index("wbMenusKeydownPart1(")
    assert "!e.ctrlKey && !e.metaKey && !e.altKey" in listener
