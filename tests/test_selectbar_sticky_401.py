"""A selection bar parks flush at its scroller's top and never under a rival (L-world-class-401).

`scratchpad/ui-sweeps/selstick.js` found two faults in the sticky selection bars
(INBOX 165), measured at 1440x900 on a fresh notebook:

- **Library bars parked 4px low.** The Library's sections scroll on their own
  and carry `scroll-padding-block: var(--ring-room)` (a focused control's ring
  keeps its room). Chromium shrinks a sticky box's inset by the scroll
  padding too, so `top: 0` stopped the bar at y = 4 with the list showing
  through the gap above it. The bar takes the room back from its own `top`.
- **Notes: the dock and the batch bar stopped in one band.** Both are sticky at
  the strip's height (dock `top: 46px`, bar `top: 46px`), so while a selection
  was live the bar sat over the dock (rects 106 to 152 and 106 to 156). The bar
  carries its own Done and Select all, so the dock lets go while the bar is up.

Source locks: the layout itself is measured by the sweep.
"""

from __future__ import annotations

import re

from tests._css_paths import css_text


def _rule(css: str, selector: str) -> str:
    """The declaration block that follows `selector` as the last selector before `{`."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    start = 0
    while (at := css.find(selector, start)) != -1:
        brace = css.find("{", at)
        between = css[at + len(selector) : brace]
        if brace != -1 and "}" not in between and between.strip() == "":
            return css[brace + 1 : css.find("}", brace)]
        start = at + 1
    return ""


def test_library_selection_bars_take_back_the_scroll_padding():
    """Source text: where a sticky bar parks is a pixel position that only the cascade decides; the sweep selstick measures it."""
    css = css_text()
    body = _rule(css, ".library-view-section .selectbar")
    assert "top: calc(var(--selectbar-top) - var(--ring-room))" in body, body


def test_the_notes_dock_lets_go_while_the_batch_bar_is_up():
    """Source text: the :has() override is the whole fix, and selstick measures the dock against the bar in a browser."""
    css = css_text()
    sel = '#tab-notes #browse:has(> #batch-bar:not(.hidden)) > .dock[data-dock-name="notes"]'
    body = _rule(css, sel)
    assert "position: static" in body, body
