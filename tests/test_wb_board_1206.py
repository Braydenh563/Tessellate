"""Source text: key handlers and CSS in classic scripts cannot run under pytest; the running app was driven for each row (L-whiteboard-95 and after)."""

from __future__ import annotations

from tests._app_js import frontend_text

NODE = frontend_text("whiteboard-map-node.js")


def test_ctrl_enter_while_typing_inserts_a_parent_like_the_selected_topic():
    keys = NODE[NODE.index("wbBuildMapNode.keys = function") :]
    keys = keys[: keys.index("//: **The ink a core node")]
    assert "wbMapInsertParent(id)" in keys
    # Sibling below while typing moved to Alt+Enter so Ctrl+Enter means one thing.
    assert "event.altKey" in keys


def test_shape_tool_enter_places_a_shape_and_item_menu_has_a_key():
    edit = frontend_text("whiteboard-textedit.js")
    assert "wbPlaceShapeAtCentre(window.currentTool)" in edit
    assert "async function wbPlaceShapeAtCentre" in frontend_text("whiteboard-caps.js")
    keys = frontend_text("whiteboard-menus-keys.js")
    assert 'e.key === "F10" && e.shiftKey)) && wbSelectedItem && !wbIsMap()' in keys
    assert "if (wbOpenItemMenuByKey(e)) return null;" in keys
    assert "wbOpenContextMenuFor(wbSelectedItem.kind" in keys


def test_find_is_debounced_and_the_rail_park_is_once_per_frame():
    pan = frontend_text("whiteboard-pan.js")
    assert "setTimeout(findNow, 120)" in pan
    style = frontend_text("whiteboard-style.js")
    assert 'if (wbFillContextBar() === "rail") wbParkContextSoon();' in style
    # `afterFrames(fn, 1)` is the app's one requestAnimationFrame wrapper (prefs.js): still one frame, still once.
    assert "afterFrames(" in style[style.index("function wbParkContextSoon") :][:400]


def test_toasts_stand_above_the_board_zoom_cluster():
    """Toasts stand above the board zoom cluster: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "07-whiteboard-misc.css").read_text()
    # The rule keys on a body class the board code sets, not a body-wide :has() (tests/test_css_body_has.py).
    assert "body.wb-canvas-open #toast-box" in text


def test_row_99_copy_fixes():
    gallery = frontend_text("boards-gallery.js")
    assert 'empty?.classList.toggle("hidden", boards.length > 0);' in gallery
    assert "Undone: ${step}" in frontend_text("whiteboard-textedit.js")
    assert "Tap to select" in frontend_text("whiteboard-hints.js")
    assert "Write in the shape or label" not in frontend_text("whiteboard-commands.js")


def test_row_100_focus_goes_somewhere_real():
    assert "wbFocusMenuFirst" in frontend_text("whiteboard-menus.js")
    assert 'e.key !== "ArrowDown"' in frontend_text("whiteboard-menus.js")
    assert "wbExportReturnFocus(returnFocus)" in frontend_text("whiteboard-export.js")
    gallery = frontend_text("boards-gallery.js")
    assert '$("library-boards-search")?.focus()' in gallery
    assert '$("whiteboard-container")?.focus' in gallery


def test_rows_104_105_106_source():
    assert "with no connector" in frontend_text("whiteboard-interchange.js")
    assert "announceTool(tool)" in frontend_text("whiteboard-hints.js")
    assert 'd.data.alt || d.data.name' in frontend_text("whiteboard-items.js")
    assert '"Scroll right"' in frontend_text("scroll-row.js")
