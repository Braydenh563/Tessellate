"""L-ui-modernisation-277: the note row's ⋯ button is `--control-h` tall on a phone (the meta line's own height, 10-responsive.css,
owner "half off the corner"), which a computed-height sweep reads as 32px under the 44px floor. Its target is 44px
anyway: a transparent `::after` overhang (01-forms-settings.css) centred on it, measured at 390 with `elementFromPoint`
down the button's centre line, 44px of 2px steps. This pins the pair: the short button never loses its overhang.

Reads source text because a hit area is a computed-style fact at 390px that needs a browser; the text pins the CSS pair a sweep measured with `elementFromPoint`.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"


def test_the_short_phone_menu_button_keeps_its_44px_overhang() -> None:
    # The phone rule sits in 07's phone block on the merged base (PR 227), not 10-responsive.css.
    phone = (CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    block = phone[phone.index("#entry-list > li .menu-wrap > button {"):][:200]
    assert "min-height: 0;" in block and "height: var(--control-h);" in block
    forms = (CSS / "01-forms-settings.css").read_text(encoding="utf-8")
    start = forms.index("#entry-list .menu-wrap > button::after {")
    rule = forms[start:][:700]
    assert "position: absolute;" in rule
    assert "inset-block: min(0px, calc(50% - var(--target-min) / 2));" in rule


def test_welcome_footer_folds_to_one_row_on_phones() -> None:
    """L-ui-modernisation-278: "Skip the tour" folds to "Skip" on phones and the footer's gaps tighten,
    so Skip, Back and Start the tour share one row at 360 and 320 (measured, tops equal)."""
    css = (ROOT / "frontend/css/04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert "@media (max-width: 599.98px) {\n  .onboarding-skip-tail {\n    display: none;" in css
    assert ".onboarding-footer > .row {\n    gap: var(--space-1);" in css
    assert "onboarding-footer" in (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    js = (ROOT / "frontend/js/onboarding.js").read_text(encoding="utf-8")
    assert 'skip.setAttribute("aria-label", "Skip the tour")' in js
