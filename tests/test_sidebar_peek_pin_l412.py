"""A collapsed sidebar peeked open takes a press on its pin, and has an opaque ground.

L-ui-modernisation-412 (the owner, 2026-12-12): "I collapsed the notes sidebar but the
pin button doesnt register hover or click so I cant expand it permanently again".
Measured on Notes at 1440 (dark): the peeked toggle's z-index was 3 (the base rule's
`--layer-raised` + 1) under the sticky head's 4 (`--layer-stuck`), so
`elementFromPoint` at the pin's centre returned `.sidebar-head`; the pinned-open
rule (05-sidebars-themes.css) already lifts it to `--layer-stuck` + 1. The same
flyout drew on `.card`'s `--card`, which carries `--glass-opacity`, so a lowered
glass slider let the page's text show through the category list.
"""

from __future__ import annotations

from tests._css_paths import CSS_DIR

PEEK = ".layout-sidebar-collapsed>.sidebar-collapsed:hover .sidebar-collapse-toggle,"


def _block(css: str, selector_start: str) -> str:
    at = css.find(selector_start)
    assert at >= 0, selector_start + " is gone"
    start = css.index("{", at)
    return css[start + 1 : css.index("}", start)]


def _css() -> str:
    return (CSS_DIR / "07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_the_peeked_toggle_stands_above_the_sticky_head():
    body = _block(_css(), PEEK)
    assert "z-index: calc(var(--layer-stuck) + 1)" in body, (
        "the peeked pin sits under the sticky head (z 4) and takes no hover or press"
    )


def test_the_peeked_flyout_has_an_opaque_ground():
    css = _css()
    at = css.find(".layout-sidebar-collapsed>.sidebar-collapsed:hover,\n.layout-sidebar-collapsed>.sidebar-collapsed:is(:focus-visible, :has(:focus-visible)) {\n  box-shadow")
    assert at >= 0, "the hover-peek rule moved"
    body = _block(css, ".layout-sidebar-collapsed>.sidebar-collapsed:hover,\n.layout-sidebar-collapsed>.sidebar-collapsed:is(:focus-visible, :has(:focus-visible)) {\n  box-shadow")
    assert "background-color: var(--modal-bg-opaque)" in body, (
        "the flyout floats over the page on `--card`, which a lowered glass slider makes see-through"
    )
