"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-125: an item's drag grip shows on hover, focus and selection only; touch (no hover) keeps it.

Measured 2026-12-20, 1440x900: two text boxes at rest read grip opacity 1 before, 0 after; the hovered box reads 1.
2026-12-22 (L-general-3290): nor in a selection of many. Ctrl+A on 300 text boxes at 4x faded in 300 grips: 242 ms
to paint with them, 149 ms without (medians of four).
"""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css").read_text()


def test_grip_hidden_at_rest_only_where_hover_exists():
    block = CSS.split("@media (hover: hover) and (pointer: fine) {\n  .wb-object:not(:hover, :focus-within, .wb-selected:not(.wb-in-group)) > .wb-object-grip {")[1].split("\n}\n")[0]
    assert "opacity: 0" in block
