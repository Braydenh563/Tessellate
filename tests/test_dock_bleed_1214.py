"""Source text: the owner, 2026-12-14: "I can still see the hovered borders behind the floating docks and also I can
still see content at the top sliver above the floating dock" (the Notes dock and the Library docks). The first answer
painted corner tiles and a band over what showed. Since L-ui-modernisation-3060 there is nothing to paint over: a
stuck dock spans its card edge to edge with square corners, and sticks against the strip (Notes) or at its own
scroller's top (Library), so a row can pass under it but never above or beside it."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"
NOTES = (CSS / "sidebar-folds-lazy.css").read_text(encoding="utf-8")
LIBRARY = (CSS / "library-lazy.css").read_text(encoding="utf-8")
SHELL = (CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8")
SIDEBARS = (CSS / "05-sidebars-themes.css").read_text(encoding="utf-8")

NOTES_SEL = '#tab-notes .dock[data-dock-name="notes"][data-scrolled="1"]'
LIBRARY_SEL = '.library-view-section .dock[data-dock-name^="library"][data-scrolled="1"]'
BOTH = ((NOTES, NOTES_SEL), (LIBRARY, LIBRARY_SEL))


def _rule(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_the_dock_spans_its_card_with_square_corners():
    rule = _rule(SHELL, ".card > .dock:first-child")
    assert "calc(-1 * var(--card-pad-x))" in rule and "border-radius: 0;" in rule


def test_the_notes_dock_sticks_against_the_strip():
    """The token is the strip's height plus its margin, rounded: the margin comes off, and 1px for the rounding."""
    assert "top: calc(var(--notes-sticky-top) - var(--space-4) - 1px);" in SIDEBARS


def test_the_edge_below_keeps_its_fade_and_nothing_is_painted_above():
    for css, sel in BOTH:
        below = _rule(css, sel + "::after")
        assert "top: 100%;" in below and "height: var(--space-6);" in below
        assert "linear-gradient(to bottom, var(--modal-bg-opaque), transparent)" in below
        assert "backdrop-filter" not in below and "pointer-events: none;" in below
        assert sel + "::before" not in css


def test_the_strip_stays_above_the_dock():
    assert "z-index: calc(var(--layer-stuck) + 2);" in SIDEBARS
    assert "z-index: calc(var(--layer-stuck) + 1);" in SIDEBARS
