"""Source text: the suite cannot see layout, so this holds the rule's shape; the numbers are the sweep. Selection ticks on a coarse pointer: a 44px target, a half-size drawn box (L-ui-modernisation-214).

Measured at 390px with a coarse pointer (a reminder row's tick): the input is 44x44 with a transparent
border and ground and no shadow, and its `::before` draws a 22x22 box. The suite cannot see layout, so
this holds the rule's shape; the numbers are the sweep.
"""

import re
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"
CSS = (CSS_DIR / "07-whiteboard-misc.css").read_text()


def _coarse_block() -> str:
    start = CSS.index("A 44px target, a lighter box")
    head = CSS.index("@media (pointer: coarse) {", start)
    return CSS[head : CSS.index("/* --- a list of rows reads as a list", head)]


def test_the_input_loses_its_frame_and_keeps_the_target():
    block = _coarse_block()
    frame = block[: block.index("::before")]
    assert re.search(r"border-color: transparent;\s*background: transparent;\s*box-shadow: none;", frame)
    assert "width:" not in frame, "the input keeps its --target-min size; only the drawing shrinks"


def test_the_drawn_box_is_half_the_target():
    block = _coarse_block()
    assert "width: calc(var(--target-min) / 2);" in block
    assert "height: calc(var(--target-min) / 2);" in block
    for owner in (".library-card-tick", ".doc-list-tick"):
        assert owner in block
    #: A reminder's box is drawn at one size for a mouse and a finger inside the same target (2026-12-22).
    rows = CSS_DIR.joinpath("reminders-lazy.css").read_text(encoding="utf-8")
    assert "inset: calc((100% - 1.25rem) / 2);" in rows


def test_a_checked_tick_fills_the_drawn_box_not_the_frame():
    block = _coarse_block()
    assert re.search(r":checked::before\s*\{\s*background: var\(--accent\);", block)
