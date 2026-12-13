"""Source text: the roles are set by menus.js in a browser and the suite has no DOM; the wbtopbar sweep reads the accessibility tree live.

A submenu's wrapper carries `role="none"`, so a `role="menu"` owns only menu parts (wbtopbar sweep).

`buildMenuGroupButton` (menus.js) wraps each submenu trigger and its menu in a `div.menu-group`.
With no role, the board's Arrange, View and Board menus had children of `role="menu"` that were
generic divs. `none` keeps the wrapper out of the tree; the menu's keyboard code already reads
`:scope > .menu-group > [role="menuitem"]`.
"""

from __future__ import annotations

from tests._app_js import app_js_text, frontend_text


def test_the_submenu_wrapper_is_presentational() -> None:
    js = app_js_text()
    start = js.index("function buildMenuGroupButton")
    head = js[start : start + 400]
    assert 'groupWrap.className = "menu-group";' in head
    assert 'groupWrap.setAttribute("role", "none");' in head


def test_the_view_menus_columns_are_presentational() -> None:
    js = frontend_text("whiteboard.js")
    start = js.index("function wbStampMenuRoles")
    body = js[start : start + 1400]
    # the selector reads `:scope > .wb-menu-col` since the clipboard split; the column still gets `none`
    assert '.wb-menu-col")' in body and '"none"' in body.split('.wb-menu-col")')[1][:200]
