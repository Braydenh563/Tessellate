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
