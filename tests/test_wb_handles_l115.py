"""Source text: hit areas and names are read from the stylesheet and the builders; a browser sweep measured them. L-whiteboard-115.

Resize and rotate grips are drawn 10 and 12 px but reach 24 px across with a mouse and 44 with a finger, are
named for a screen reader, and thin out (corners only) on a small item. Keyboard resize is the Format panel's
width and height fields.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend/css/library-lazy.css").read_text()
JS = ROOT / "frontend/js"


def test_the_grips_reach_24_with_a_mouse_and_44_with_a_finger():
    mouse = re.search(r"\.wb-resize-handle::after,\s*\.wb-rotate-handle::after \{[^}]*inset: -8px;", CSS)
    assert mouse, "8px padding box + 2 x 8px = 24px"
    coarse = re.search(r"@media \(pointer: coarse\) \{\s*\.wb-sketch-resize-handle \{\s*stroke-width: 34px;", CSS)
    assert coarse, "10px grip + 34px stroke = 44px"
    assert re.search(r"@media \(pointer: coarse\) \{[^@]*\.wb-resize-handle::after,\s*\.wb-rotate-handle::after \{\s*inset: -18px;", CSS)
    assert re.search(r"\.wb-sketch-resize-handle \{\s*stroke: transparent;\s*stroke-width: 14px;", CSS)


def test_every_grip_builder_names_its_handle():
    for name in ("whiteboard.js", "whiteboard-items.js"):
        src = (JS / name).read_text()
        assert "wbNameHandle.label(handle)" in src and '"Rotate handle"' in src, name
    assert (JS / "whiteboard-handles.js").read_text().count(".call(wbNameHandle)") == 4


def test_a_small_item_keeps_its_corners_only():
    assert "wb-thin-grips" in (JS / "whiteboard-render.js").read_text()
    assert re.search(r"\.wb-thin-grips \.wb-resize-handle:where\(\[data-handle=\"n\"\]", CSS)
