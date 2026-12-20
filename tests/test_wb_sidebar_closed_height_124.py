"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code.

L-whiteboard-124: a closed board sidebar ends with its last tab instead of a full-height empty column.

Measured 2026-12-20, 1440x900, empty board: the closed rail was 675px tall (aside 685px); after the fix 140px (aside 150px);
opened, the aside keeps its full height with the panel.
"""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "07-whiteboard-misc.css").read_text()


def test_closed_sidebar_sizes_to_its_tabs():
    assert ".wb-sidebar:has(> .wb-sidebar-panel.hidden) {\n  bottom: auto;\n  min-height: 0;\n}" in CSS
