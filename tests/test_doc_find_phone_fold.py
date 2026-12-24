"""Source text: L-documents-1346, and the owner's 2026-12-22 call that one options button serves every width. Measured at 390: the collapsed
panel is one row of five targets; the menu's rows say their state and a pick flips the option."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_options_are_one_state_labelled_menu_at_every_width():
    js = (ROOT / "frontend/js/documents-find-panel.js").read_text(encoding="utf-8")
    assert '"on" : "off"' in js and '"cm-search-options"' in js
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    #: One menu, not a set for a phone and another for the rest.
    assert "cm-search-fold" not in js + css and "cm-search-toggle" not in js + css
