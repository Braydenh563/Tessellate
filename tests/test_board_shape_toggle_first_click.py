"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1586: the first press on the Shapes button opens the shapes, not a tool nobody chose."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_no_default_shape_tool():
    js = (ROOT / "frontend/js/whiteboard-render.js").read_text()
    # One rule for the dock's three folded lists since 1222: only Connect, whose button already draws a link, starts with one.
    assert 'last: name === "connect" ? "link-straight" : null' in js


def test_toggle_opens_menu_when_no_tool_chosen():
    js = (ROOT / "frontend/js/whiteboard-toolsheet.js").read_text()
    body = js[js.index("function wbWireToggleGestures") :][:1200]
    assert "!getLastTool()" in body and "wbOpenDockedMenu(menu, toggle)" in body
