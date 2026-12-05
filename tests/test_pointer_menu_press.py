"""Source text: the touch-hold menu is a pointer-event handler in markdown.js that pytest cannot run, so the test holds that it ignores the opening lift.

L-general-83: a menu opened by a touch hold ignores the lift that opened it.

The companion menu (and every `openMenuAtPoint` menu) opens under the finger on a hold; the release then clicked the row
beneath it, ran it and closed the menu (companionmenu sweep, 1280x800@1.5 long-press, both runs). A pointer's click is
taken only after a `pointerdown` on the menu; a keyboard or scripted click (`detail` 0) is untouched."""

from __future__ import annotations

from pathlib import Path

MARKDOWN = Path(__file__).resolve().parents[1] / "frontend" / "js" / "markdown.js"


def test_a_pointer_click_needs_a_press_that_began_on_the_menu() -> None:
    text = MARKDOWN.read_text(encoding="utf-8")
    body = text[text.index("function openMenuAtPoint("):][:3600]
    assert 'menu.addEventListener("pointerdown", () => { pressedOnMenu = true; }, true);' in body
    guard = body[body.index('menu.addEventListener("click"'):][:260]
    assert "event.detail > 0 && !pressedOnMenu" in guard
    assert "event.stopPropagation();" in guard
    # Opened before the guard is attached, so the menu it guards is the one that is shown.
    assert body.index("openActionMenu(menu, opener);") < body.index('menu.addEventListener("click"')
