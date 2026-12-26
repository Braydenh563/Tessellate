"""Source text: the owner's 2026-12-14 report (Enter started an edit unasked; the inline editor's foot ran out of its card). Both are focus and layout facts measured in a browser by a scratch sweep; a test here can only hold the rules that fixed them."""

from __future__ import annotations

from tests._app_js import app_js_text
from tests._css_paths import sheets

CSS = sheets("05-sidebars-themes.css")


def _rule(selector: str) -> str:
    start = CSS.index(f"\n{selector} {{") + 1
    return CSS[start : CSS.index("}", start)]


def test_enter_opens_a_card_only_when_the_keyboard_put_the_focus_on_it():
    """Source text: a click focuses the card's `<li>` and a dialog or save puts the focus back on it, so Enter
    there must not edit; only a Tab or an arrow that landed on the card marks it (measured in Chrome, where
    `:focus-visible` is already true at the Enter keydown, so it cannot be the test)."""
    code = app_js_text()
    nav = code[code.index("function initEntryListKeyboardNav("):]
    nav = nav[: nav.index("window.wireNotesRail")]
    branch = nav[nav.index('event.key === "Enter" && event.target === current'):]
    assert "event.repeat || chosen !== current" in branch[:1200]
    assert branch.index("chosen !== current") < branch.index("Edit this note")
    assert ":focus-visible" not in branch[: branch.index("Edit this note")].replace("`:focus-visible`", "")
    assert '"pointerdown"' in nav and "chosen = null" in nav
    for key in ('"Tab"', '"ArrowDown"', '"ArrowUp"', '"Home"', '"End"'):
        assert key in nav[: nav.index('event.key === "Enter"')]


def test_the_note_edit_foot_wraps_and_its_buttons_shrink_to_the_card():
    """Source text: the count, two icons and the Cancel and Save pair are about 413px; measured by forcing the
    card's width, the buttons ran 13px out at 400, 73 at 340 and 153 at 260 until the foot wrapped (0 over at
    every width from 200 to 1854 after, a scratch sweep)."""
    foot = _rule(".note-edit-foot")
    assert "flex-wrap: wrap" in foot and "max-width: 100%" in foot and "min-width: 0" in foot
    actions = _rule(".note-edit-actions")
    assert "flex-wrap: wrap" in actions and "margin: 0 0 0 auto" in actions
    assert "flex-wrap: nowrap" not in actions
