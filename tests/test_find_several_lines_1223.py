"""Find and Replace hold several lines (the owner, 2026-12-23: "can the find and replace in the document editor handle multi-line??").

The two helpers of documents-find-panel.js run in node; what is searched is CodeMirror's, whose `literal` decides whether `\\n` typed
as two characters is a line break."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

PANEL = frontend_text("documents-find-panel.js")
HELPERS = re.search(r"const DOC_FIND_LINES = .*?\n(function|const) docFindKeys", PANEL, re.S).group(0).rsplit("\n", 1)[0]


def _run(body: str) -> object:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", HELPERS + "\n" + body], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_a_field_grows_with_its_lines_up_to_five():
    assert _run(
        """const box = { rows: 1, value: "a" }; const seen = [];
        for (const value of ["a", "a\\nb", "a\\nb\\nc", "1\\n2\\n3\\n4\\n5\\n6\\n7", "a"]) { box.value = value; seen.push([docFindRows(box), box.rows]); }
        console.log(JSON.stringify(seen));"""
    ) == [[False, 1], [True, 2], [True, 3], [True, 5], [True, 1]]


def test_ctrl_enter_writes_a_line_break_and_plain_enter_is_left_to_find():
    press = """const told = [];
        const target = (tagName) => ({ tagName, selectionStart: 1, selectionEnd: 2, value: "abc",
          setRangeText(t, a, b) { this.value = this.value.slice(0, a) + t + this.value.slice(b); }, dispatchEvent(e) { told.push(e.type); } });
        const go = (tag, keys) => { const at = target(tag); return [docFindLine({ key: "Enter", preventDefault() {}, target: at, ...keys }), at.value]; };
        console.log(JSON.stringify([go("TEXTAREA", { ctrlKey: true }), go("TEXTAREA", { metaKey: true }), go("TEXTAREA", {}), go("BUTTON", { ctrlKey: true }), told]));"""
    assert _run(press) == [[True, "a\nc"], [True, "a\nc"], [False, "abc"], [False, "abc"], ["input", "input"]]


def test_words_are_taken_as_typed_unless_they_are_a_pattern():
    """A path like C:\\new is found as it is written; with Regular expression on, `\\n` is a line break."""
    assert "literal: !on.regexp" in PANEL
