"""Devibecode owner calls, 2026-11-29 (L-world-class-896, 897, 902, 903): the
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
    css = _css("08-consistency.css")
    tick = _rule(css, ".library-card .library-card-tick")
    assert "left: var(--space-3)" in tick and "right:" not in tick
    # Rows keep the tick on the left too: no right inset survives there.
    rows = _rule(css, ".library-list .library-card .library-card-tick")
    assert "right:" not in rows
    # The icon steps aside while the tick is drawn over it (no layout shift).
    assert ".library-card-tick ~ .library-card-icon" in css


def test_897_focused_page_editor_draws_a_hairline_accent_edge():
    css = _css("09-editor.css")
    rule = _rule(css, ".doc-editor .cm-editor.cm-focused:not(.doc-content-code)")
    assert "outline: 1px solid var(--accent)" in rule
    # Inside the box, so no pane's overflow can clip it; tokens only.
    assert "outline-offset: -1px" in rule
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb", rule)
