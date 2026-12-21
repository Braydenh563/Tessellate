"""Source text: L-documents-1346. Measured at 390 (scratchpad/ui-sweeps/docfindbar.js): collapsed panel 164 to 111 px, expanded 271 to 218 px,
tools one row of five targets; the fold menu rows say their state and a pick flips the option (Match case 240 matches to 1)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_phone_folds_the_options_into_a_state_labelled_menu():
    js = (ROOT / "frontend/js/documents-find-panel.js").read_text(encoding="utf-8")
    assert '"on" : "off"' in js and "cm-search-fold" in js
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    phone = css[css.index("@media (max-width: 599.98px)", css.index(".cm-search-fold")) :]
    assert ".cm-search-fold {\n    display: inline-block;" in phone[:1600]
    assert ".cm-search-toggle" in phone[:1900]
