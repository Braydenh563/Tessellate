"""L-mindmap-31: a branch drag with link sketches keeps the map's index, colours and layout for the drag.

Each move is a task of its own, so the per-pass memo of `wbMapCrossLinkLook` was rebuilt (the whole map's
index, colours and layout) on every move that touched a link; the linked drag cost twice the plain one."""

from tests._app_js import frontend_text


def _look() -> str:
    js = frontend_text("whiteboard-map-radial.js")
    return js[js.index("function wbMapCrossLinkLook(") : js.index("wbMapCrossLinkLook.ends =")]


def test_the_memo_is_held_while_the_branch_layer_is_live():
    look = _look()
    assert "wbMapDragLayer.live" in look
    # Dropped on its own when the layer closes (the gesture it was made for is no longer live).
    assert "wbMapCrossLinkMemo.gesture !== gesture" in look
    # A pass outside a drag still resets by microtask.
    assert "if (!gesture) queueMicrotask(" in look


def test_the_held_looks_cannot_grow_for_ever():
    assert "looks.size > 2000" in _look()
