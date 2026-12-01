"""Source text: a size, clip or fade is measured only in a running browser (the sweeps); this pins the CSS rule that gives it.

Documents, Notes and Library keep their rows, rings and labels apart at every
zoom and resolution (L-world-class-871; the owner, 2026-11-11: "make sure the
wrapping and ui issues arent an issue anywhere else from zoom or resolution").

Measured by `scratchpad/ui-sweeps/wrapzoom-docs.js` and `wrapzoom-notes.js`
over ten viewports. These pin what each fix rests on.
"""

from __future__ import annotations

from tests._css_paths import FORMER_08, FORMER_10, sheets  # 08-consistency.css was dissolved (UI plan 13b)

from tests._app_js import documents_text
from tests._css_paths import CSS_DIR


def test_the_strip_fits_with_its_own_group_at_the_end_of_the_row():
    """The note strip's group was mounted before the extras (pairs, menu), so
    the fit measured its right edge mid-row (1053 of 1222) and folded nothing;
    the trim then moved it to the end and the row ran 185px past its column
    (scroll 1088, client 903 at 1280x720). The group goes last before the fit
    measures."""
    docs = documents_text()
    fit = docs[docs.index("function fitDocToolbarRow") :]
    fit = fit[: fit.index("\n  //: More says")] if "\n  //: More says" in fit else fit
    put_back = fit.index("bar.appendChild(tools)")
    assert put_back < fit.index("const measurable"), "the group is moved after it is measured"
    trim = docs[docs.index("function trimDocToolbarGroup") :]
    trim = trim[: trim.index("const shown = ")]
    assert "bar.appendChild(tools)" not in trim, "one put-back, in the fit, not two"


def _rule(css: str, selector: str) -> str:
    start = css.index("\n" + selector + " {")
    return css[start : css.index("}", start)]


def test_the_diagram_ask_box_keeps_the_rings_room_in_the_framed_pane():
    """The Ask box is prepended to the framed pane, outside its scroller, so no
    padding stood between its controls and the pane's `overflow: hidden`: the
    send button's ring lost 2px at the top and the Suggestions row's both sides
    (wrapzoom-docs, diagram states, 1280x720). The scroller's own padding."""
    css = (CSS_DIR / "diagram-lazy.css").read_text(encoding="utf-8")
    rule = _rule(css, ".dgm-pane.dgm-framed > .dgm-ai")
    assert "padding: var(--space-2) var(--space-2) 0" in rule


def test_the_board_find_bar_gives_its_tag_filter_a_width_the_shell_keeps():
    """`.wb-search-tag` sits on the hidden native select; the shell is the flex
    item and shrank to 23px in the 30rem bar, "Any tag" cut to a fragment
    (scroll 35 in 21). The shell takes the 7rem and the bar is wide enough."""
    lazy = (CSS_DIR / "library-lazy.css").read_text(encoding="utf-8")
    rule = _rule(lazy, ".wb-search-tag,\n.wb-search-bar .select-shell:has(> .wb-search-tag)")
    assert "flex: 0 0 auto" in rule and "width: 7rem" in rule
    misc = (CSS_DIR / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "max-width: min(38rem, 80vw)" in _rule(misc, ".wb-search-bar")


def test_the_timeline_body_holds_its_scrollers_ring_room():
    """The scroller bleeds a ring's width (4px) each side so its first control's
    ring is not cut; the body that holds it took that as 4px of scrollable
    overflow (1211 in 1207 at 1280x720). The body takes the same room."""
    css = sheets(*FORMER_08)
    rule = _rule(css, ".timeline-body")
    assert "padding-inline: var(--ring-room)" in rule
    assert "margin-inline: calc(-1 * var(--ring-room))" in rule


def test_an_hour_cell_holds_its_two_rows_and_the_border():
    """Two 1.25rem rows, the gap and the top border need 45px of the hour's
    3rem; the cell's own 4px padding top and bottom made 53 and cut the second
    row (or its "+n more") by 1px (wrapzoom-notes, calendar Day and Week,
    1440x900 and up). The hour cell takes no block padding."""
    css = (CSS_DIR / "timeline-calendar-lazy.css").read_text(encoding="utf-8")
    rule = _rule(css, ".timeline-cal-cell.timeline-cal-hourcell")
    assert "padding-block: 0" in rule


def test_the_library_filter_strip_does_not_bleed_past_a_card_without_padding():
    """Under 1100 the Library controls card sheds its padding, so the strip's
    4px negative inline margin (ring room) stood 4px past the card and made
    its scroll width 941 for 937 (wrapzoom-notes, 960x540 at 2x). Like the
    notes column, the strip keeps its right room as padding only."""
    css = sheets(*FORMER_10)  # the rule moved to 07 when 10's component rules left it
    start = css.index("\n  #tab-library .library-filters.library-filters {")
    rule = css[start : css.index("}", start)]
    assert "margin-right: 0" in rule
