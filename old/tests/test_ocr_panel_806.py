"""Source text: the panel's scroll heights need a layout engine; the sweep measures them.

L806: the OCR workspace's right panel scrolls as one.

The owner (2026-11-12): its bottom scroll section is crushed very short by the
sections above it (caption, description, model read). Measured with a long
caption, a vision reading and a Tesseract reading beside it: the section list
was 0 px tall at 1366x768 and 1280x720 and 84 px at 1440x900 (scrollHeight
3,202), because it was the only thing in the column allowed to shrink. Now the
column is the scroller, the list keeps its own height, and the reading's
actions stay in reach (stuck to its foot then, in the tool row now).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAZY = (ROOT / "frontend/css/ocr-lazy.css").read_text(encoding="utf-8")


def _body(css: str, selector: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found = [m.group(1) for m in re.finditer(r"(?:^|[}\s])" + re.escape(selector) + r"\s*\{([^{}]*)\}", css)]
    assert found, selector
    return "\n".join(found)


def test_the_column_scrolls_and_the_list_is_not_crushed():
    column = _body(LAZY, ".ocr-regions")
    assert "overflow-y: auto" in column
    listing = _body(LAZY, ".ocr-region-list")
    assert "flex: none" in _body(LAZY, ".ocr-regions > :not(.hidden)") and "overflow-y: auto" not in listing, (
        "the list is a second scroller again: the sections above crush it to 0 px at laptop heights"
    )


def test_the_actions_stay_in_reach_outside_the_scroller():
    """They stuck to the column's foot, a second bar of actions, until 2026-12-22; now they are in
    the one tool row (the thumb bar on a phone), which the column's scroll never moves."""
    html = (ROOT / "frontend/surfaces/ocr.html").read_text(encoding="utf-8")
    column = html.index('class="ocr-regions"')
    for ident in ("ocr-read-split", "ocr-copy-all", "ocr-to-chat", "ocr-save-split"):
        assert html.index(f'id="{ident}"') < html.index('class="ocr-panes"') < column, ident
