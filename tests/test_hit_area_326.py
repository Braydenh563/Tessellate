"""L-ui-modernisation-326: small chips, swatches and wiki links take presses out to `--target-min` (WCAG 2.5.8)."""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_the_overlay_covers_chips_swatches_and_wiki_links():
    text = (CSS / "01-forms-settings.css").read_text(encoding="utf-8")
    head = text.index("**Hit area**")
    block = text[head : head + 1400]
    for sel in (".chip-interactive", ".suggested-tag-take", ".wiki-link", ".swatch-option"):
        assert sel in block
    assert "calc((100% - max(var(--target-min), 1.5rem)) / 2)" in block
