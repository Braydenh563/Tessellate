"""A press on the Notes tab draws the sidebar it owes (owner 2026-12-05: the
fold carets gone from Categories and Most used).

`renderSidebar` on a hidden tab only marks the list stale (INBOX 1741) and
`renderEntries` pays that debt when it sees `data-stale`. The tab bar's press
(phone-shell.js, INBOX 1516) cleared `data-stale` to "" before its deferred
`renderEntries`, so the debt was forgotten: after boot on the dashboard and a
press on Notes, 0 category rows and 0 fold toggles (Playwright, 1440).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _press_then_draw() -> dict:
    shell = (JS_DIR / "phone-shell.js").read_text(encoding="utf-8")
    press = re.search(r'    if \(button\.dataset\.tab === "notes" && \(?\$\("entry-list"\)\.dataset\.stale(?: \|\| window\.notesSidebarOwed\))?\) \{.*?\n    \}\n', shell, re.S)
    assert press, "the Notes press's stale branch is gone from phone-shell.js"
    notes = (JS_DIR / "notes-list-view.js").read_text(encoding="utf-8")  # renderEntries moved there (L-world-class-914)
    start = notes.index("function renderEntries(appendOnly = false) {")
    guard = notes[notes.index("\n", start) + 1 : notes.index("\n", notes.index("renderSidebar()", start))]
    script = f"""
const window = {{ notesSidebarOwed: false }};
const list = {{ dataset: {{ stale: "1" }} }};
const notesTab = {{ classList: {{ contains: () => false }} }};
const $ = (id) => id === "entry-list" ? list : notesTab;
let sidebars = 0;
function renderSidebar() {{ sidebars += 1; }}
function renderEntries() {{
{guard}
  delete list.dataset.stale;
}}
const owed = [];
const afterFrames = (fn) => owed.push(fn), setTimeout = (fn) => owed.push(fn); // the frame, then the task after it
const button = {{ dataset: {{ tab: "notes" }} }};
{press.group(0)}
while (owed.length) owed.shift()();
process.stdout.write(JSON.stringify({{ sidebars, stale: list.dataset.stale ?? null }}));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_notes_press_on_a_stale_list_draws_the_sidebar_once() -> None:
    got = _press_then_draw()
    assert got == {"sidebars": 1, "stale": None}, got
