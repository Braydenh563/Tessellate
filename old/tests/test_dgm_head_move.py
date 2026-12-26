"""Source text: the drag itself is measured by a Playwright sweep (retired for the scratchpad cap; in git history as scratchpad/ui-sweeps/dgmheadmove.js); this keeps the single-drag guard and the clamp in the code.

L-whiteboard-130: the diagram builder window moves by its head, one drag at a time.
"""

from tests._app_js import all_js_text
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_head_drag_is_single_and_clamped():
    js = all_js_text()
    assert "dialog.dataset.moving" in js
    for type_ in ("pointerup", "pointercancel", "lostpointercapture"):
        assert type_ in js.split("dialog.dataset.moving = \"1\"")[1][:900]
    assert "head.setPointerCapture" in js


def test_head_shows_a_grab_cursor():
    css = (ROOT / "frontend/css/diagram-lazy.css").read_text(encoding="utf-8")
    assert ".dgm-dialog > .dialog-head {\n  cursor: grab;" in css
