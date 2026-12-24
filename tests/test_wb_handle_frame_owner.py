"""Source text: a lone item's grips live in `.wb-handle-frame`, outside the item (L-whiteboard-121), so every
handler that found the item with `closest()` from a grip lost it.

Measured with `scratchpad/ui-sweeps/canvasconventions.js`: the first click of a double-click on the turn grip read as
bare canvas and cleared the selection, so the reset never ran (rotation stayed 30, the server kept 30); and
`wbgroupguides.js` counted 0 of 8 grips on a card selected alone."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _body(path: str, start: str, length: int = 1600) -> str:
    text = (JS / path).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at : at + length]


def test_a_click_on_a_framed_grip_is_not_a_click_on_the_canvas():
    click = _body("whiteboard-pointer.js", 'wbInstances.on("click"', 900)
    guard = re.search(r'closest\?\.\("([^"]+)"\)\) return;', click)
    assert guard and ".wb-handle-frame" in guard.group(1)


def test_a_press_on_a_framed_grip_is_not_bare_canvas():
    assert ".wb-handle-frame" in _body("whiteboard-view.js", "function wbIsBareCanvas", 260)


def test_the_rotation_reset_and_the_fit_find_the_item_through_the_frame():
    assert "wbArmHandles.owner(grip" in _body("whiteboard-items.js", "async function wbResetRotation", 200)
    fit = _body("whiteboard-pointer.js", '".wb-resize-handle, .wb-map-resize-grip"', 900)
    assert "wbArmHandles.owner(handle" in fit
    assert 'handle.closest(".wb-object, .node-card")' not in fit
