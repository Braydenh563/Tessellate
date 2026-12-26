"""Source text: menuFoot is extracted from its classic script and run in node with stub bars (no module exports).

L-documents-1349: at 390x844 the document ⋯ list ran to y 836, its last rows
under the phone tab dock (top 786) and the documents thumb bar. A menu's
usable foot is the top of the highest bottom bar drawn, or the keyboard."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "frontend" / "js" / "menus.js"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _foot(bars, inner=844, keys=""):
    text = SRC.read_text(encoding="utf-8")
    start = text.index("function menuFoot(")
    fn = text[start : text.index("\n  }\n", start) + 4]
    script = (
        "const bars = %s; const window = { innerHeight: %d };"
        "const getComputedStyle = () => ({ getPropertyValue: () => %s });"
        "const document = { documentElement: {}, querySelectorAll: () => bars.map(([top, h, shown]) => ({"
        " getBoundingClientRect: () => ({ top, height: h }), checkVisibility: () => shown })) };\n%s\n"
        "console.log(menuFoot());"
    ) % (json.dumps(bars), inner, json.dumps(keys), fn)
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return float(out.stdout)


def test_phone_tab_dock_is_the_foot():
    assert _foot([[786, 58, True]]) == 786


def test_the_highest_drawn_bar_wins():
    assert _foot([[870, 30, True], [786, 58, True], [730, 52, True]]) == 730


def test_a_hidden_or_offscreen_bar_is_ignored():
    assert _foot([[700, 50, False], [900, 30, True], [0, 0, True]]) == 844


def test_the_keyboard_is_a_foot():
    assert _foot([[786, 58, True]], keys="344px") == 500
