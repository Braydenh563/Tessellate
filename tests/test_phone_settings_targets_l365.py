"""Source text: target sizes and wrapping are rendered layout pytest cannot measure, so these read the CSS that sets them.

Phone Settings: persona faces reach 44px and model badges wrap (L-ui-modernisation-365).

Measured at 390: `.persona-mark` 36x36; "In use for chat" 82px of text in a 59px
box (the one-row badges clipped their last label).
"""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")


def _phone_block():
    start = CSS.index("On a phone the labels wrap rather than clip")
    return CSS[start : CSS.index("\n}\n\n", CSS.index("@media", start) + 1)]


def test_badges_wrap_on_a_phone():
    block = _phone_block()
    assert re.search(r"\.model-card-badges \{\s*flex-wrap: wrap;", block)
    assert re.search(r"last-child \{\s*flex-shrink: 0;", block)


def test_persona_faces_are_44px_on_a_phone():
    assert re.search(r"\.persona-row > \.persona-mark \{\s*width: max\(2\.25rem, var\(--target-min\)\);\s*height: max\(2\.25rem, var\(--target-min\)\);", _phone_block())
