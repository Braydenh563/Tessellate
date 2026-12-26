"""L-ui-modernisation-3246: compact choice buttons drew 24px and the dock search
26px, under the 28px floor. Measured after at 1440 and 1024: a press lands 13.5px
above and below a segment's middle, the search input is 28, the dock stays 46."""

from __future__ import annotations

from tests._css_paths import css_glob_text


def test_a_segment_reaches_the_floor_and_the_search_input_fills_it():
    css = css_glob_text()
    assert ".dock .seg > button::before,\n  .seg-compact > button::before {" in css
    assert "inset-block: min(0px, calc((100% - var(--target-min)) / 2));" in css
    assert "  min-height: var(--target-min);\n  margin-block: -1px;\n}" in css
