"""Source text: each rule is a CSS or markup rule that exists only in the stylesheets and the page; no layout engine runs in pytest (the ledger holds the measured numbers).

Devibecode owner calls, 2026-11-29 (L-world-class-896, 897, 902, 903): the
rules that carry each, pinned where they live. The measured numbers are in the
LEDGER close notes; these keep the shape from being undone."""

import re
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parent.parent / "frontend" / "css"


def _css(name: str) -> str:
    text = (CSS_DIR / name).read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _rule(text: str, selector: str) -> str:
    match = re.search(r"(?:^|[},;\s])" + re.escape(selector) + r"\s*\{([^}]*)\}", text)
    assert match, f"no rule for {selector!r}"
    return match.group(1)


def test_896_library_tick_sits_left_so_tab_order_matches_reading_order():
    css = _css("library-lazy.css")
    tick = _rule(css, ".library-card .library-card-tick")
    # Drawn over the icon it stands in for, so the title beside it never moves (the owner, 2026-12-23).
    assert "left: calc(var(--space-6)" in tick and "right:" not in tick
    # Rows keep the tick on the left too: no right inset survives there.
    rows = _rule(css, ".library-list .library-card .library-card-tick")
    assert "right:" not in rows
    # The icon steps aside while the tick is drawn over it (no layout shift).
    assert ".library-card-tick ~ .library-card-icon" in css


def test_897_focused_page_editor_draws_a_hairline_accent_edge():
    """Intent moved (the design pass, 2026-12-22): the edge is still one accent hairline that shows while the
    page takes keys, but it is the page's top line, under the dock, and not a frame round the text column."""
    css = _css("09-editor.css")
    rule = _rule(css, ".doc-dock:has(~ .doc-panes .doc-editor:focus-within)")
    assert "border-bottom-color: var(--accent)" in rule
    # The line itself is the dock's own, always drawn, so nothing moves on focus.
    assert "border-bottom: 1px solid var(--divider)" in _rule(_css("04-chat-dock-appearance.css"), ".doc-main > .doc-dock.dock:first-child")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb", rule)
    # Forced colours draw every border alike, so the box stays there.
    assert re.search(r"@media \(forced-colors: active\) \{\s*\.doc-editor \.cm-editor\.cm-focused \{\s*outline: 1px solid", css)


def test_902_subtab_floor_is_off_the_box_and_the_line_is_the_box():
    """902 took the 4.5rem floor off the box. The floor then sat on the line, wider than a short
    word's box, and crossed into the next tab's line (the owner 2026-12-06, underlines clash):
    the line is the box now, like the chosen tab's glide, so the strip's gap stays between lines."""
    css = _css("05-sidebars-themes.css")
    box = _rule(css, ":is(.notes-subtabs, .library-subtabs) > button")
    assert "min-width: var(--target-min)" in box and "4.5rem" not in box
    assert ":is(.notes-subtabs, .library-subtabs) > button::after" not in css
    line = _rule(css, ".tabs-line > button::after")
    assert "inset-inline: 0" in line and "width" not in line


def test_903_first_run_dashboard_is_two_filled_columns_and_only_then():
    css = _css("first-run-lazy.css")
    state = (
        "#tab-dashboard:not(.hidden):has(> .dash-first-steps:not(:empty)):has(> #dash-grid > .dash-widget):not("
        ":has(> #dash-grid > .dash-widget ~ .dash-widget))"
    )
    assert state in css, "the two-column layout must be keyed to the first-run state alone"
    block = css[css.index("@media (min-width: 820px)") :]
    assert "grid-template-columns: repeat(2," in block
    assert re.search(re.escape(state) + r"\s*>\s*\.dash-first-steps\s*\{[^}]*grid-column: 1", block)
    assert re.search(re.escape(state) + r"\s*>\s*#dash-grid\s*\{[^}]*grid-column: 2", block)
    # The grid's own auto-fill would leave the one card a third wide: a column.
    assert "display: flex" in block and "flex-direction: column" in block
    # Owner 2026-12-14 (L-general-589, 590): each card is its own height and starts at the top of the row.
    assert "align-self: start" in block and "align-self: stretch" not in block and "!important" not in block
