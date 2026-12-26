"""INBOX 1572 (the owner, 2026-11-03): the Notes capture bar is its own zone.

1572: "the quick notes adding row at the top of the notes is a little trippy to use and i sometimes
click it instead of the top search bar or buttons by accident". Measured at 1440 before: the row sat
9.6px under the dock (18.6px under the search field), looked like a second search field, and a focus
opened the card in the flow, pushing the list down 256px. Now it is its own zone: a divider and
`--space-6` above it, one quiet row at rest (no field look), and the card opens over the list so
nothing below moves.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests import _js_scope
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parent.parent
INDEX = index_html_text()
CSS = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
CARD_CSS = (ROOT / "frontend" / "css" / "capture-card-lazy.css").read_text(encoding="utf-8")
#: capture-card.js is one closure now (ranked row 37a); the tests slice or run its private functions, so they read it as it was before it was wrapped (`_js_scope.unwrapped`): same code, same assertions.
CARD = _js_scope.unwrapped((ROOT / "frontend" / "js" / "capture-card.js").read_text(encoding="utf-8"))


def _rule(sheet: str, selector: str) -> str:
    """The body of the last rule whose selector list is exactly `selector`."""
    found = [m.group(1) for m in re.finditer(r"(?:^|[}/])\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", sheet)]
    assert found, f"no rule for {selector}"
    return found[-1]


def _bar() -> str:
    start = INDEX.index('id="capture-bar"')
    return INDEX[start : INDEX.index('<ul id="entry-list"', start)]


# --- 1572: the bar is its own zone ----------------------------------------------------------------


def test_the_bar_sits_a_gap_below_the_docks_line_and_draws_none_of_its_own():
    """The dock is the card's head since 2026-12-22 and its bottom line is the divider; a second line under it read as
    an empty band."""
    rule = _rule(CSS, ".capture-bar")
    assert "margin: var(--space-4) 0" in rule
    assert "border" not in rule and "background" not in rule
    head = _rule(CSS, ".card > .dock:first-child")
    assert "border-color: transparent transparent var(--border)" in head


def test_the_row_at_rest_is_quiet_text_with_no_field_look():
    rule = _rule(CSS, ".capture-bar-row .capture-bar-input")
    assert "background: none" in rule or "background: transparent" in rule
    assert "border: 0" in rule and "box-shadow: none" in rule
    # it lights on the pointer and the keyboard, the way a ghost button does
    assert ".capture-bar-row .capture-bar-input:hover" in CSS


def test_the_row_controls_are_pinned_to_the_body_control_height():
    """Unslop 24: the row was 36.4 and the picture button 28. Both take the body
    control height; since the iconfloor sweep (L-general-80) the finger floor wins
    under touch, so the pin is the larger of the two, on both properties."""
    rule = _rule(CSS, ".capture-bar-row .capture-bar-input,\n.capture-bar-row .capture-bar-icon")
    pin = "max(var(--control-h-body), var(--target-min))"
    assert f"  height: {pin}" in rule and f"min-height: {pin}" in rule


def test_the_note_todo_seg_left_the_bar_and_to_do_is_an_icon_that_opens_the_card_in_that_mode():
    bar = _bar()
    assert "capture-bar-modes" not in bar and 'class="seg' not in bar
    # INBOX 1811: the button is named for the list it opens; the mode it opens is read from its class in
    # showCaptureCard (its unread data-mode attribute was dropped), so the mode is asserted there.
    button = re.search(r"<button[^>]*id=\"capture-bar-list\"[^>]*>", bar).group(0)
    assert "capture-bar-icon" in button and "icon-only" in button
    assert 'aria-label="' in button and 'title="' in button
    assert 'id="capture-bar-picture"' in bar and "capture-bar-icon" in re.search(r"<button[^>]*id=\"capture-bar-picture\"[^>]*>", bar).group(0)
    show = CARD[CARD.index("function showCaptureCard(") :]
    assert 'from?.closest?.(".capture-bar-list") ? "todo"' in show[: show.index("\nfunction ")]


def test_the_card_opens_over_the_list_so_a_focus_moves_nothing():
    bar_open = _rule(CSS, ".capture-bar.is-open .capture-bar-row")
    assert "visibility: hidden" in bar_open and "display: none" not in bar_open
    assert "position: relative" in _rule(CSS, ".capture-bar")
    card = _rule(CARD_CSS, ".capture-card")
    assert "position: absolute" in card and "z-index: 2;" in card
    assert "background: var(--modal-bg-opaque)" in card
    # a floating surface on the glass-off list takes no blur
    assert "backdrop-filter" not in card


def test_the_hit_areas_do_not_overlap_the_dock_above_or_each_other():
    """Static half of the 1440 and 390 measure (elementFromPoint): the row sits below a divider, and its
    three controls are flex siblings with a gap, none of them absolutely placed over another."""
    assert "gap: var(--space-3)" in _rule(CSS, ".capture-bar-row")
    assert "position: absolute" not in _rule(CSS, ".capture-bar-row .capture-bar-input")
