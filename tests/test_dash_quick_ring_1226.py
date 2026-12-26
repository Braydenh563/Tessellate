"""The quick access block has no card, so its end controls stand on the page's right edge.

The page scroller clips there (its right gutter is the scrollbar's), and an outside focus ring on the last
tile or on the block's menu lost that side (gaps.js, 1440 rest/tab/dashboard)."""

from __future__ import annotations

from tests._css_paths import css_text


def test_the_quick_access_ring_is_drawn_inside():
    assert ".dash-quicklinks :is(button, a):focus-visible {\n  outline-offset: -2px;\n}" in css_text()
