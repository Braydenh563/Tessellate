"""The owner's lag log, 2026-12-22: `nameMarkBuddyLook` 100 to 190 ms, 78 to 154 of it forced layout, on a tab press.

The look's last question ("which lines of the page would this place cover?") walked every word of the page: each asked
every ancestor's style for its scroller, and `checkVisibility` with no option lays out a row `content-visibility: auto`
is skipping to answer. On Contents with 1,180 notes the longest look was 461 ms at 4x CPU, and 3,016 once its rows were
skipped off screen; the longest look anywhere is 250 with the walk passing what is skipped.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _function(src: str, head: str) -> str:
    start = src.index(head)
    indent = re.match(r" *", src[src.rfind("\n", 0, start) + 1 :]).group(0)
    return src[start : src.index(f"\n{indent}}}", start) + len(indent) + 2]


def test_a_walk_over_the_page_passes_what_the_browser_is_skipping() -> None:
    state = frontend_text("avatars-state.js")
    for walk in ("drawnWords(root) {", "rootWords(root) {"):
        body = _function(state, walk)
        assert "checkVisibility" in body
        assert re.findall(r"checkVisibility\??\.?\(\s*\)", body) == [], f"{walk} lays out every skipped row to ask it"
        assert "contentVisibilityAuto: true" in body
    assert "nmb.drawnWords(page)" in _function(frontend_text("avatars-shape.js"), "function nameMarkBuddyDenseWords(")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_page_of_words_asks_each_ancestor_once() -> None:
    code = (
        "let asked = 0; const document = { body: {}, documentElement: {} }; const nmb = { place: {} };\n"
        "const getComputedStyle = (n) => { asked += 1; return { overflowY: n.over || 'visible' }; };\n"
        + _function(frontend_text("avatars-ride.js"), "function nameMarkBuddyScroller(")
        + """
const box = { over: "auto", scrollHeight: 900, clientHeight: 100, parentElement: { parentElement: document.body } };
const list = { parentElement: box };
const rows = Array.from({ length: 100 }, () => ({ parentElement: { parentElement: list } }));
const loose = { parentElement: { parentElement: document.body } };
const plain = rows.map((r) => nameMarkBuddyScroller(r)); const alone = asked; asked = 0;
const known = new Map(); const kept = rows.map((r) => nameMarkBuddyScroller(r, known));
const together = asked;
console.log(JSON.stringify({ alone, together, same: kept.every((k, i) => k === plain[i] && k === box), loose: nameMarkBuddyScroller(loose, known) }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"alone": 300, "together": 102, "same": True, "loose": None}
