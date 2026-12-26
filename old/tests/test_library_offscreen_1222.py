"""Source text: the CSS halves need a layout engine and pytest has none; the observer runs in node.

The owner's lag log, 2026-12-22: Library sub-tab presses 104 to 176 ms, a chooser on Contents opened by key 536 ms.

Contents drew every note's row (9,757 elements restyled for 20 on screen) and Skills built its cards twice a visit: put
away, its grid measured 0 wide and was dealt into one column. At 4x CPU with 1,180 notes, a press on Contents took 880 ms
and takes 376.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


@pytest.mark.parametrize("selector", [".contents-list > li", ".skills-col > .skill-card:not(:focus-within)"])
def test_a_long_list_skips_what_is_off_screen(selector: str) -> None:
    body = re.search(rf"^{re.escape(selector)} \{{(.*?)\n\}}", CSS, re.S | re.M).group(1)
    assert "content-visibility: auto;" in body
    assert re.search(r"contain-intrinsic-size: auto [\d.]+rem;", body), "without a size the scrollbar jumps"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_skills_grid_put_away_is_not_dealt_again() -> None:
    src = frontend_text("library-create-skills.js")
    start = src.index("function watchSkillColumns(")
    code = (
        """
let report = null; let deals = 0; let skillColumnsObserver = null;
globalThis.ResizeObserver = class { constructor(fn) { report = fn; } observe() {} disconnect() {} };
const $ = () => null;
const renderSkillCards = () => { deals += 1; };
const skillColumnCount = (grid) => (grid.clientWidth ? Math.floor(grid.clientWidth / 300) : 1);
"""
        + src[start : src.index("\n}\n", start) + 3]
        + """
const grid = { isConnected: true, clientWidth: 900, dataset: { cols: "3" } };
watchSkillColumns(grid);
const at = (width) => { grid.clientWidth = width; deals = 0; report(); return deals; };
console.log(JSON.stringify({ away: at(0), back: at(900), narrower: at(600) }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"away": 0, "back": 0, "narrower": 1}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_library_grid_asks_for_no_frame_unless_its_columns_moved() -> None:
    """Read in the next frame, the count laid out the arriving page: 236 ms over seven visits at 4x CPU, to change nothing."""
    src = frontend_text("library-doc-types.js")
    start = src.index("function watchLibraryColumns(")
    code = (
        """
let report = null; let frames = []; let draws = 0; let libraryColumnsObserver = null; let libraryColumnsShown = 3;
globalThis.ResizeObserver = class { constructor(fn) { report = fn; } observe() {} };
const requestAnimationFrame = (fn) => frames.push(fn);
const renderLibrary = () => { draws += 1; };
const libraryColumnCount = (grid) => (grid.clientWidth ? Math.floor(grid.clientWidth / 300) : 1);
"""
        + src[start : src.index("\n}\n", start) + 3]
        + """
const grid = { clientWidth: 900 };
watchLibraryColumns(grid);
const at = (width) => {
  grid.clientWidth = width; frames = []; draws = 0; report();
  const inside = draws; const asked = frames.length; frames.forEach((fn) => fn());
  return [inside, asked, draws];
};
console.log(JSON.stringify({ same: at(900), away: at(0), narrower: at(600) }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"same": [0, 0, 0], "away": [0, 0, 0], "narrower": [0, 1, 1]}
