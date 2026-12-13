"""Source text: a size, clip or fade is measured only in a running browser (the sweeps); this pins the CSS rule that gives it.

The board's zoom level is a finger's target on a touch screen.

phonechrome.js at 390 (touch, mobile) read `input.value-field-input 53x28` in the board's bottom-right
zoom dock, beside zoom buttons that take the 44px floor: the field reads as text and sizes to its
digits (value-field.css, `min-height: 0`), so on a phone the one control that sets the zoom by typing
was the smallest in the dock. A coarse pointer gives it the target floor, like the dock's buttons."""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def test_the_zoom_level_field_takes_the_target_floor_on_a_coarse_pointer():
    """Source text: a coarse-pointer media rule needs touch emulation; the phonechrome sweep measures the 44px target."""
    at = CSS.index(".whiteboard-floating-panel .wb-zoom-level .value-field-input {")
    after = CSS[at : at + 900]
    block = re.search(
        r"@media \(pointer: coarse\) \{\s*\.whiteboard-floating-panel \.wb-zoom-level \.value-field-input \{([^}]*)\}",
        after,
    )
    assert block, "no coarse-pointer rule for the zoom level's field"
    assert "box-sizing: border-box" in block.group(1)
    assert "min-height: var(--target-min)" in block.group(1)
