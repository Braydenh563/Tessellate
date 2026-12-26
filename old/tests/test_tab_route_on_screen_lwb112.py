"""Source text: a tab press needs the whole app to drive, so the helper is lifted and run under node with a stub DOM.

L-whiteboard-112: with a board open, a trip to Notes and back to the Library left the address at
'#/library' though the board was still on screen, so a reload landed on the Library's All list. The
address a tab press writes names what the tab shows.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _run(board_id, canvas_hidden: bool, view_hidden: bool, tab: str = "library"):
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        pytest.skip("node is not installed")
    text = (JS / "navigation-tabs.js").read_text(encoding="utf-8")
    m = re.search(r"(?m)^switchTab\.sectionOnScreen = .*?\n};\n", text, re.S)
    assert m, "navigation-tabs.js has no switchTab.sectionOnScreen"
    script = f"""
const hidden = {{ "wb-canvas-view": {json.dumps(canvas_hidden)}, "library-view-whiteboard": {json.dumps(view_hidden)} }};
const document = {{ getElementById: (id) => (id in hidden ? {{ classList: {{ contains: (c) => c === "hidden" && hidden[id] }} }} : null) }};
const window = {{ currentBoardId: {json.dumps(board_id)} }};
const switchTab = {{}};
{m.group(0)}
console.log(JSON.stringify(switchTab.sectionOnScreen({json.dumps(tab)})));
"""
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_switch_tab_records_what_is_on_screen() -> None:
    text = (JS / "navigation-tabs.js").read_text(encoding="utf-8")
    body = text[text.index("async function switchTab(") :]
    body = body[: body.index("\n}\n")]
    assert "recordTabVisit(name, switchTab.sectionOnScreen(name))" in body


def test_an_open_board_names_itself() -> None:
    assert _run(3, canvas_hidden=False, view_hidden=False) == "board:3"


def test_nothing_open_names_only_the_tab() -> None:
    assert _run(3, canvas_hidden=True, view_hidden=False) is None
    assert _run(3, canvas_hidden=False, view_hidden=True) is None
    assert _run(None, canvas_hidden=False, view_hidden=False) is None
    assert _run(3, canvas_hidden=False, view_hidden=False, tab="notes") is None


def test_the_map_pane_wrapper_keeps_the_helper() -> None:
    """The map's pane wraps `switchTab` once the Graph tab has loaded; the wrapper lost the helper, so every later tab press threw."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        pytest.skip("node is not installed")
    text = (JS / "graph-canvas-pane.js").read_text(encoding="utf-8")
    m = re.search(r'(?m)^ *for \(const name of \["switchTab".*?\n    }\n', text, re.S)
    assert m, "graph-canvas-pane.js has no switchTab wrapper loop"
    script = f"""
const window = {{}};
const graphPaneFollow = () => {{}};
async function switchTab(name) {{ return switchTab.sectionOnScreen(name); }}
switchTab.sectionOnScreen = (name) => "seen:" + name;
window.switchTab = switchTab;
{m.group(0)}
window.switchTab("library").then((v) => console.log(JSON.stringify([v, typeof window.switchTab.sectionOnScreen, window.switchTab !== switchTab])));
"""
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout) == ["seen:library", "function", True]
