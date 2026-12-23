"""Source text: the suite cannot see layout, so this holds the rule's shape; the numbers are the sweep.

A selection tick keeps its 44px target on a finger, and draws a 1.25rem box in the middle of it, for a finger and a
mouse alike (the owner, 2026-12-23: the drawn box took a 16px icon's place and lay against the title).
"""

import re
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"
CSS = (CSS_DIR / "07-whiteboard-misc.css").read_text()


def _coarse_block() -> str:
    #: One rule for a finger and a mouse since 2026-12-23: the drawing is lighter for both, not in a coarse block alone.
    start = CSS.index("A 44px target, a lighter box")
    head = CSS.index("*/", start)
    return CSS[head : CSS.index("/* --- a list of rows reads as a list", head)]


def test_the_input_loses_its_frame_and_keeps_the_target():
    block = _coarse_block()
    frame = block[: block.index("::before")]
    assert re.search(r"border-color: transparent;\s*background: transparent;\s*box-shadow: none;", frame)
    assert "width:" not in frame, "the input keeps its --target-min size; only the drawing shrinks"


def test_the_drawn_box_is_lighter_than_the_target():
    block = _coarse_block()
    #: 1.25rem in the middle of the 44px target (it was half the target, 22px); the target itself is untouched.
    assert "inset: calc((100% - 1.25rem) / 2);" in block
    for owner in (".library-card-tick", ".doc-list-tick"):
        assert owner in block
    #: A reminder's box is drawn at one size for a mouse and a finger inside the same target (2026-12-22).
    rows = CSS_DIR.joinpath("reminders-lazy.css").read_text(encoding="utf-8")
    assert "inset: calc((100% - 1.25rem) / 2);" in rows


def test_a_checked_tick_fills_the_drawn_box_not_the_frame():
    block = _coarse_block()
    assert re.search(r":checked::before\s*\{\s*background: var\(--accent\);", block)
