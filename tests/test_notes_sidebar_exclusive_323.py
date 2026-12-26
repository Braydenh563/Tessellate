"""Source text: the Notes sidebar is one exclusive choice (L-ui-modernisation-323).

Private then All lit both rows (the query stayed in the box); All clears every sidebar filter.
"""

from __future__ import annotations

import json
import subprocess

from tests._app_js import frontend_text


def test_sidebar_picks_drop_the_query_rows() -> None:
    js = frontend_text("notes-sidebar.js")
    assert 'const SIDEBAR_QUERIES = ["tag:meeting", "is:private"]' in js
    pick = js.split("function sidebarPickCategory(category) {", 1)[1].split("}", 1)[0]
    assert "clearSidebarQuery(!category)" in pick
    toggle = js.split("drawSidebar.toggleFilter = (drafts) => () => {", 1)[1].split("\n", 2)[1]
    assert "clearSidebarQuery(false)" in toggle


def test_one_current_row_for_every_query_row() -> None:
    js = frontend_text("notes-sidebar.js")
    assert "!SIDEBAR_QUERIES.includes(noteSearch)) markSidebarRowCurrent(li)" in js


def test_notes_that_could_not_be_read_are_not_counted_as_none() -> None:
    """L-general-4810: with GET /entries answering 500 the sidebar said All 0."""
    body = frontend_text("notes-sidebar.js").split("drawSidebar.counted = ", 1)[1].split(";\n", 1)[0]
    script = f"""const out = []; let allEntries = []; const loadEntries = {{ failed: true }}; const counted = {body};
out.push(counted(0)); allEntries = [1, 2]; out.push(counted(2)); loadEntries.failed = false; allEntries = []; out.push(counted(0));
process.stdout.write(JSON.stringify(out));"""
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    #: An empty library says no figure either (DESIGN.md "Numbers", L-ui-modernisation-6958).
    assert json.loads(ran.stdout) == ["", 2, ""]
    failed = frontend_text("notes-list-load.js").split("  if (loadEntries.failed) {", 1)[1].split("\n  }", 1)[0]
    assert "renderSidebar();" in failed
