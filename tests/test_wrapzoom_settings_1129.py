"""Settings keeps its switch rows off each other at every zoom and resolution
(wrapzoom-settings.js, L-world-class-871).

A switch row hangs `--space-3` plus its border into the group's padding on both
sides (08-consistency.css, "hung switch rows"). In the Tools grid the rows are
cell-mates, so the hang has to fit in the column gap or the left column's row
runs under the right one's: measured at 1280x720 with the old 12.8px gap, the
rows ended at 763.4 and began at 758.2, 5.2px of overlap in every line.
"""

from __future__ import annotations

from tests._css_paths import CSS_DIR

WIDGETS_CSS = (CSS_DIR / "03-dashboard-widgets.css").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_the_tools_grid_gap_holds_both_hung_rows_and_the_space_between():
    """Source text: overflow, clipping and sizes are only measured in a running browser (the sweeps); this pins the CSS rule that gives them."""
    gap = _rule(WIDGETS_CSS, "#tool-list").split("gap:", 1)[1].split(";", 1)[0]
    # two hangs (space-3 + the 1px border each) plus the visible space-5
    assert "var(--space-5)" in gap
    assert gap.count("var(--space-3)") == 1 and "2 *" in gap, gap


FORMS_CSS = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")


def test_a_hint_row_keeps_its_question_mark_beside_the_last_line_of_words():
    # `wrap` let a title as wide as the row drop the "?" to a line of its own
    """Source text: overflow, clipping and sizes are only measured in a running browser (the sweeps); this pins the CSS rule that gives them."""
    rule = _rule(FORMS_CSS, ".setting-hint-row")
    assert "flex-wrap: nowrap" in rule, rule
