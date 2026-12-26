"""Source text: which element a rule reaches is the fault here, and the layout itself is measured in the browser.

Owner, 2026-12-22: "the files tab is cooked". The rule that makes every Library
panel fill the window also set `display: flex` on the panel, which beat the
grid Files puts a file and its list side by side with: the open file became a
30px column under the list. A panel may be given a height, never a layout,
unless the only thing in it is its empty state.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_filling_the_window_never_changes_how_a_panel_is_laid_out():
    text = re.sub(r"/\*.*?\*/", "", "\n".join(p.read_text(encoding="utf-8") for p in sorted(CSS.glob("*.css"))), flags=re.S)
    rules = [(selector, body) for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)", text) if ".library-view-section" in selector and "> section.card" in selector]
    assert any("min-height: 100%" in body for _, body in rules), "the panels no longer reach the foot of the window"
    for selector, body in rules:
        if re.search(r"(?<![-\w])display:", body):
            assert ":has(" in selector and ".empty-state" in selector, selector.strip()
