"""The preview's count is what Import will do: a note already here cannot be ticked, so it is never counted."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from tests._app_js import frontend_text


def _run(body: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = frontend_text("app-import.js")
    words = text[text.index("const importWords = "):text.index("function readRow(")]
    helpers = "const UPDATE_OFF = '&update=0';\nconst nounCount = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;\nconst notesAndBoards = (n) => nounCount(n, 'note');\n"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(helpers + words + body)
    try:
        return json.loads(subprocess.run([node, handle.name], capture_output=True, text=True, timeout=60, check=True).stdout)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def test_a_note_already_here_cannot_be_ticked_unless_importing_it_does_something():
    got = _run("""
const rows = [{key: "a", already: true}, {key: "b"}, {key: "c", already: true, missing: 1}, {key: "d", already: true, edited: true}];
const ask = importWords("Obsidian", rows, 0);
console.log(JSON.stringify(rows.map(ask.locked)));
""")
    assert got == [True, False, False, False]


def test_nothing_new_says_so():
    got = _run("""
const rows = [{key: "a", already: true}];
console.log(JSON.stringify(importWords("Obsidian", rows, 0).count([false])));
""")
    assert got == "Everything here is already in your notes."


def test_the_preview_does_not_ask_to_untick_when_nothing_can_be_ticked():
    got = _run("""
const seen = (row) => importWords("Obsidian", [row], 0).sub;
console.log(JSON.stringify([seen({ already: true }), seen({ already: false })]));
""")
    assert ["Untick" in line for line in got] == [False, True]


def test_the_report_button_is_made_with_its_words_so_it_is_never_squared():
    """`smallButton("")` adds `icon-only`, which stayed once the words arrived: a 141px square."""
    assert 'smallButton(words(), "", async' in frontend_text("app-import.js")
