"""Board audit rows of 2026-12-06 (L-whiteboard-95 and after), read from source."""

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
    keys = frontend_text("whiteboard-menus-keys.js")
    assert 'e.key === "F10" && e.shiftKey)) && wbSelectedItem && !wbIsMap()' in keys
    assert "if (wbOpenItemMenuByKey(e)) return null;" in keys
    assert "wbOpenContextMenuFor(wbSelectedItem.kind" in keys
