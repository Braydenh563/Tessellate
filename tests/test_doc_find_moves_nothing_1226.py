"""Source text: the panel and the menus are DOM built by script; `docFindUnder` is run.

Opening Find moves nothing in a wide pane, and line numbers have doors where people look.

The owner, 2026-12-26: "find and replace forces a new line on the documents, also how do I toggle line numbers??"
Measured at 1440 before: the first line went from y=111 to y=195 on Ctrl+F; after: 111 to 111, and 148 only when the
match stepped to sits on a first line under the panel."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


PANEL = _read("frontend/js/documents-find-panel.js")


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_only_a_match_under_the_panel_asks_for_room():
    helper = re.search(r"const docFindUnder = .*?\n  };\n", PANEL, re.S).group(0)
    script = f"""const DOC_FIND_GAP = 4; {helper}
    const box = {{ left: 700, right: 1100, top: 100, bottom: 146 }};
    const at = (left, right, top, endTop = top) => docFindUnder({{ left, top, bottom: top + 24 }}, {{ right, top: endTop }}, box);
    console.log(JSON.stringify([at(720, 760, 113), at(500, 540, 113), at(720, 760, 150), at(500, 540, 113, 137), at(720, 760, 60)]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    #: under it, left of it, below it, wrapped across the column, scrolled above it
    assert json.loads(out) == [37, 0, 0, 37, 0]


def test_a_wide_pane_is_given_no_room_by_opening():
    body = PANEL[PANEL.index("const clear = () => {") : PANEL.index("const reveal = ")]
    assert body.index("if (!tight)") < body.index("roomFor(room)"), "a wide pane returns before any room is given"
    assert "reveal();" in PANEL and 'isUserEvent("select.search")' in PANEL
    css = _read("frontend/css/library-lazy.css")
    assert ".cm-editor[data-find-room] .cm-content" in css
    assert ".cm-editor:has(.cm-search) .cm-content" not in css, "the panel's presence alone moves no text"


def test_line_numbers_are_in_the_menu_the_command_list_and_the_left_edge():
    assert 'id="doc-line-numbers"' in _read("frontend/surfaces/documents.html")
    assert '"doc-line-numbers-row"' in _read("frontend/js/documents-file-kind.js")
    command = re.search(r'\{ id: "line-numbers".*?\},', _read("frontend/js/documents-commands.js"), re.S).group(0)
    assert "line numbers" in command and "docToggleLineNumbers()" in command and "code: true" not in command
    findings = _read("frontend/js/documents-findings.js")
    assert findings.count("docLineNumberMenuAt(event.target") == 2, "the right-click and the hold"
    assert "docToggleLineNumbers" in findings
