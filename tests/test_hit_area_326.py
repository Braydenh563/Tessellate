"""Source text: the overlay rule is CSS only a browser could draw, so its words are checked. L-ui-modernisation-326: small chips, swatches and wiki links take presses out to `--target-min` (WCAG 2.5.8)."""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_the_overlay_covers_chips_swatches_and_wiki_links():
    """The overlay covers chips swatches and wiki links: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = (CSS / "01-forms-settings.css").read_text(encoding="utf-8")
    head = text.index("**Hit area**")
    block = text[head : head + 1400]
    for sel in (".chip-interactive", ".suggested-tag-take", ".wiki-link", ".swatch-option"):
        assert sel in block
    assert "calc((100% - max(var(--target-min), 1.5rem)) / 2)" in block
