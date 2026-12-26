"""Source text: the grips are measured in a browser (sweep retired for the scratchpad cap; in git history as scratchpad/ui-sweeps/wbhandlelayer.js); this keeps the wiring in the code.

L-whiteboard-121: a lone selected card or text box draws its grips on a top layer.

The measured behaviour (every grip topmost at its centre over an overlapping item,
and a drag on the lifted grip resizing) is `scratchpad/ui-sweeps/wbhandlelayer.js`.
"""
from pathlib import Path

from tests._app_js import all_js_text

ROOT = Path(__file__).resolve().parent.parent


def test_selection_hands_a_lone_item_to_the_handle_frame():
    js = all_js_text()
    assert "wbArmHandles.frame = function" in js
    assert "wbArmHandles.frame(wanted.size === 1 && !inGroup" in js


def test_drag_code_finds_its_item_through_the_frame():
    js = all_js_text()
    assert 'wbArmHandles.owner(this, ".wb-object")' in js
    assert 'closest(".wb-handle-frame")?.parentNode' in js


def test_frame_is_a_top_layer_that_lets_the_pointer_through():
    css = (ROOT / "frontend/css/library-lazy.css").read_text()
    block = css.split(".wb-handle-frame {", 1)[1].split("}", 1)[0]
    assert "pointer-events: none" in block and "z-index: var(--layer-raised)" in block
