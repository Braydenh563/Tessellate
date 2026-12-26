"""Source text: the rule is a media-query override of a pseudo-element hit area; a unit test cannot compute layout, and the 390 px sweep that measured the 24 px hit area is a browser run. The test pins that the coarse/phone band sizes the hit area from `--target-min` (44 px there), not a literal 24px.

The code output panel's grip reaches the touch floor (L430).
"""

import re
from pathlib import Path

from tests._css_paths import css08_text

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css"


def test_run_panel_grip_hit_area_steps_up_under_touch():
    text = CSS.read_text(encoding="utf-8")
    m = re.search(
        r"@media \(max-width: 819\.98px\), \(pointer: coarse\) \{\s*"
        r"\.cm-run-panel > \.doc-run-resize\.sidebar-resize::before \{\s*"
        r"inset: calc\(\(var\(--space-2\) - var\(--target-min\)\) / 2\) 0;",
        text,
    )
    assert m, "the grip's hit area must use --target-min under touch"


def test_phone_tab_badge_anchors_on_the_glyph_corner():
    """Reads source text because the badge position is a CSS offset; the 320/390
    measurement (badge left edge 0 and 7px from the glyph's right edge) is a
    browser run and is recorded on L426."""
    css = (CSS.parent / "10-responsive.css").read_text(encoding="utf-8")
    assert re.search(
        r"@media \(max-width: 599\.98px\) \{\s*#tab-bar \.tab-badge \{\s*position: absolute;\s*top: var\(--space-1\);\s*left: calc\(50% \+ var\(--space-1\)\);",
        css,
    )


def test_settings_extras_help_ring_has_room_above_it():
    """L436: the Extras '?' ring was clipped 4px by the modal's overflow.

    Reads source text because the margin is one CSS rule and the clip was
    measured in the browser (ring top 4px outside modal-content).
    """
    css = css08_text()
    assert re.search(
        r"#settings-modal \.settings-section > \.fold-help-wrap:first-child \{\s*margin-top: var\(--space-1\);",
        css,
    )
