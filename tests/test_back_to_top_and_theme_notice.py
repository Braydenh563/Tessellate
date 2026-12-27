"""Back to top and the theme preview notice keep off the cards' words (L-ui-modernisation-9650).

Measured: at 1280x800 the arrow stood at 924,687, left of AI Skills' history column, on the cards' words; at 390
the preview notice was 110px tall (84px in one row). Source text: both are layout rules with no script to run.
"""

from __future__ import annotations

from tests._css_paths import css_text


def _rules() -> str:
    return " ".join(css_text().split())


def test_the_skill_cards_keep_a_gutter_for_the_arrow():
    assert "#library-view-skills #skills-dashboard-list { padding-inline-end: var(--scroll-top-clearance); }" in _rules()


def test_the_preview_notice_is_one_row_on_a_phone():
    assert ".toast.theme-preview-notice > .toast-actions { grid-column: 2; grid-row: 1;" in _rules()
