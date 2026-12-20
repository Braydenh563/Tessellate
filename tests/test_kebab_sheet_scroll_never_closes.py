"""Source text: the frontend has no JS test runner here; deepflows' Find at 390 shows the behaviour, and this pins the code path that gives it.

A phone's kebab sheet is fixed over the page, so a page scroll never closes it.

The 200ms grace (`tests/test_kebab_sheet_scroll_grace.py`) was not enough on a
slow CI runner: the list settling after a note opened scrolled later than that
and closed the App menu's sheet before its Find row was tapped ("element is not
visible", UI sweeps slice 3, twice on 2026-12-06).
"""

from pathlib import Path

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]


def _scroll_close_body():
    text = (ROOT / "frontend" / "js" / "menus.js").read_text(encoding="utf-8")
    start = text.index("function closeActionMenusOnScroll(")
    return text[start : text.index('window.addEventListener("scroll", closeActionMenusOnScroll', start)]


def test_sheet_menus_are_left_open_by_a_scroll():
    """Source text: a scroll returns before closing when every open menu is in a sheet."""
    body = _scroll_close_body()
    guard = "if (openMenus.every((menu) => menu._inSheet)) return;"
    assert guard in body
    assert body.index(guard) < body.index("closeActionMenus();")


def test_the_sheet_marks_its_menu():
    """Source text: the guard reads the flag `openKebabSheet` sets when it takes the menu in."""
    text = unwrapped((ROOT / "frontend" / "js" / "gesture-kit.js").read_text(encoding="utf-8"))  # the file is one wrapped scope (boot budget)
    start = text.index("function openKebabSheet(")
    assert "menu._inSheet = true;" in text[start : text.index("\n}\n", start)]
