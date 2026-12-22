"""Source text: a sheet opening, a tip and a media query need a served phone.

Audit b2 2026-12-22 on boards at 390, items 41 to 43. Measured against a
served build: the pen's tip stood clear of its bar and no tool tile was cut off
(both already fixed), but a tool's tip stayed up under the tools sheet and an
empty board named the `?` key on a touch screen."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_opening_the_tools_sheet_drops_the_tool_tip():
    """The tip sits over the dock, so it showed through the sheet's scrim."""
    sheet = frontend_text("whiteboard-toolsheet.js")
    body = sheet[sheet.index("function wbOpenToolsSheet()") : sheet.index("wbToolsSheetClose = openSheet(")]
    assert "wbFmtState.hints?.dropToolHints()" in body


def test_the_empty_board_names_no_key_on_a_touch_screen():
    """A phone has no `?` to press."""
    html = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    assert 'An empty board.<span class="wb-cue-keys"> Press ? for keys and controls.</span>' in html
    css = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.wb-empty-cue {") :][:900]
    assert "@media (pointer: coarse) {\n  .wb-cue-keys {\n    display: none;" in rule
