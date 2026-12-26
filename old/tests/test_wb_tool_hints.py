"""Source text: reads the board's script files to lift functions into node, because the page code needs a browser; the asserts are on what that lifted code returns.

L-whiteboard-10: the first time a board tool is held on this device, one line says what it does; the
dismissal is remembered per tool in prefs (`wb-tool-hint-<tool>`). Runs the module in node."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

INDEX = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


def _run(calls: list[str], stored: dict | None = None, board: dict | None = None) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"""
const wbState = {json.dumps(board or {"nodes": [{"id": 1}]})};
const saved = {json.dumps(stored or {})};
const lines = [];
const classes = () => {{ const s = new Set(["hidden"]); return {{ add: (c) => s.add(c), remove: (c) => s.delete(c), contains: (c) => s.has(c) }}; }};
const hint = {{ classList: classes(), style: {{}}, offsetWidth: 300, offsetHeight: 30, set textContent(t) {{ lines.push(t); }} }};
const host = {{ getBoundingClientRect: () => ({{ left: 0, top: 0 }}) }};
const document = {{ getElementById: (id) => ({{ "wb-tool-hint": hint, "library-view-whiteboard": host }})[id] || null, querySelector: () => null, querySelectorAll: () => [] }};
const wbOverDock = () => ({{ left: 100, top: 700 }});
const setTimeout = () => 0;
const clearTimeout = () => {{}};
const afterFrames = (fn) => fn();
const matchMedia = () => ({{ matches: false }});
const wbAnnounce = () => {{}};
const onSurface = () => {{}};
const prefs = {{ get: (k, d) => saved[k] ?? d, set: (k, v) => (saved[k] = v) }};
const wbFmtState = {{}};
const window = {{ addEventListener() {{}} }};
{frontend_text("whiteboard-hints.js")}
const shown = {json.dumps(calls)}.map((t) => wbFmtState.hints.toolHint(t));
console.log(JSON.stringify({{ shown, lines, saved, up: !hint.classList.contains("hidden"), style: hint.style }}));
"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_a_tool_is_hinted_once_and_remembered_per_tool():
    got = _run(["draw", "draw", "eraser"])
    assert got["shown"][0] and got["shown"][1] == "" and got["shown"][2]
    assert got["saved"] == {"wb-tool-hint-draw": "seen", "wb-tool-hint-eraser": "seen"}
    # A line over the dock since 1222, where it was a toast that covered the pen's options.
    assert got["lines"] == [got["shown"][0], got["shown"][2]]
    assert got["up"] and got["style"] == {"left": "100px", "top": "700px"}


def test_a_hint_goes_with_its_tool():
    got = _run(["eraser", "draw"], {"wb-tool-hint-draw": "seen"})
    assert got["shown"][0] and not got["up"]


def test_a_remembered_dismissal_stays_quiet():
    got = _run(["draw"], {"wb-tool-hint-draw": "seen"})
    assert got["shown"] == [""] and got["lines"] == [] and not got["up"]


def test_every_tool_button_has_a_hint_in_plain_copy():
    tools = sorted(set(re.findall(r'data-tool="([a-z0-9-]+)"', INDEX.read_text(encoding="utf-8"))))
    got = _run(tools)
    assert all(got["shown"]), [t for t, s in zip(tools, got["shown"]) if not s]
    for line in got["shown"]:
        assert chr(8212) not in line and "!" not in line and line.endswith(".")


def test_select_is_not_explained_on_an_empty_board():
    """Nothing to select there, and the empty board's card is already talking: the line waits for a first thing."""
    got = _run(["select"], board={"nodes": [], "objects": [], "sketches": []})
    assert got["shown"] == [""] and got["saved"] == {}
    assert _run(["select"])["shown"][0]


def test_the_tool_switch_asks_for_the_hint():
    assert "wbFmtState.hints?.toolHint(tool)" in frontend_text("whiteboard.js")
