"""One runner returns focus after every menu action (L-ui-modernisation-325)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_both_menu_builders_use_the_one_runner() -> None:
    menus = frontend_text("menus.js")
    assert "button.addEventListener(\"click\", () => buildMenuItemButton.run(button, item.run));" in menus
    assert "await buildMenuItemButton.run(button, item.run);" in frontend_text("sheets-selects.js")


def test_runner_settles_focus_to_opener_then_card_then_next_row() -> None:
    menus = frontend_text("menus.js")
    body = menus.split("function menuFocusSettle(", 1)[1].split("requestAnimationFrame(() => requestAnimationFrame(settle));", 1)[0]
    assert body.index("opener.focus") < body.index("li[data-id=") < body.index("list.children[")
    assert "held !== document.body" in body
