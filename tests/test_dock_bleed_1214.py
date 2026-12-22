"""Source text: the owner, 2026-12-14: "I can still see the hovered borders behind the floating docks and also I can
still see content at the top sliver above the floating dock" (Notes dock, dark, 1854 wide; INBOX 1904's Library docks
share the recipe). Measured before at 1854x620 (SCROLLBARS=1, a hovered note card under the stuck dock): 4 text and
border pixels in the band above the dock (the sticky offset is `Math.round(strip height + margin)`, so the dock sat
up to half a pixel lower than the `--space-4` band reached), and 55 accent pixels within 4px of the dock's sides (a
hovered card's border showed through the dock's rounded corners, which paint no ground). After: 0 and 0 in Notes and
the Library All and Documents docks, dark at 1854, 1280 and 1440 wide and light at 1440. These tests pin the band's
height from the strip's margin plus the rounding slack, and the corner tiles from the dock's own radius token."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = (ROOT / "frontend" / "css" / "sidebar-folds-lazy.css").read_text(encoding="utf-8")
LIBRARY = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
SHELL = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")

NOTES_SEL = '#tab-notes .dock[data-dock-name="notes"][data-scrolled="1"]'
LIBRARY_SEL = '.library-view-section .dock[data-dock-name^="library"][data-scrolled="1"]'
BOTH = ((NOTES, NOTES_SEL), (LIBRARY, LIBRARY_SEL))


def _rule(css: str, selector: str) -> str:
    start = css.rindex(selector + " {")
    return css[start : css.index("\n  }\n", start)]


def test_the_dock_corner_radius_is_the_token_the_tiles_use():
    assert re.search(r"\.dock \{[^}]*border-radius: var\(--radius-lg\);", SHELL)
    for css, sel in BOTH:
        for part in (_rule(css, sel + "::before"), _rule(css, sel + "::after")):
            assert "var(--radius-lg)" in part
            assert part.count("radial-gradient(") == 2


def test_the_band_above_is_the_strip_margin_plus_rounding_slack_plus_the_corner():
    for css, sel in BOTH:
        above = _rule(css, sel + "::before")
        # The box starts at the padding edge, 1px below the border box: hence the + 1px in `bottom`.
        assert "bottom: calc(100% - var(--radius-lg) + 1px);" in above
        assert "height: calc(var(--space-4) + 1px + var(--radius-lg));" in above
        assert "calc(100% - var(--radius-lg) + 1px) no-repeat;" in above
        assert "var(--modal-bg-opaque)" in above and "backdrop-filter" not in above


def test_the_edge_below_keeps_its_fade_and_covers_the_bottom_corners():
    for css, sel in BOTH:
        below = _rule(css, sel + "::after")
        assert "top: calc(100% - var(--radius-lg) + 1px);" in below
        assert "height: calc(var(--space-6) + var(--radius-lg));" in below
        assert "linear-gradient(to bottom, var(--modal-bg-opaque), transparent)" in below
        assert "backdrop-filter" not in below


def test_the_bands_are_a_pixel_wider_and_never_catch_the_pointer():
    for css, sel in BOTH:
        shared = css[css.index(f"{sel}::before,") :]
        shared = shared[: shared.index("}")]
        assert "inset-inline: -1px;" in shared and "pointer-events: none;" in shared
        assert "position: absolute;" in shared


def test_the_strip_stays_above_the_dock_and_its_band():
    shell = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert "z-index: calc(var(--layer-stuck) + 2);" in shell
    assert "z-index: calc(var(--layer-stuck) + 1);" in shell


def test_the_card_head_lies_over_the_cards_own_edge():
    """L-ui-modernisation-3060: at rest the dock is its card's head, stuck it is a floating bar. Its clear borders lie
    on the card's, so sticking changes colour and corners and moves nothing."""
    rule = SHELL[SHELL.index(".card > .dock:first-child {") :]
    rule = rule[: rule.index("}")]
    assert "calc(-1px - var(--card-pad-x))" in rule and "border-color: transparent transparent var(--border);" in rule
