"""Source text: menu markup and spacing are drawn by the browser, which this suite does not run; the shape that was driven there is held here.

The shell's menus, design pass 2026-12-22: arrows line up, a delete stands
apart, the undo list is a menu."""
from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
JS = FRONTEND / "js"
CSS = FRONTEND / "css"


def test_a_submenu_arrow_stands_at_the_trailing_edge() -> None:
    menus = (JS / "menus.js").read_text(encoding="utf-8")
    assert '"ph ph-caret-right menu-submenu-arrow"' in menus
    rule = re.search(r"\n\.menu-submenu-arrow \{([^}]*)\}", (CSS / "02-chat-graph.css").read_text(encoding="utf-8"))
    assert rule and "margin-inline-start: auto" in rule[1]


def test_the_cards_copy_rows_never_join_the_group_a_delete_ends() -> None:
    clip = (JS / "obj-clip.js").read_text(encoding="utf-8")
    body = clip.split("function objKebabRows(menu)", 1)[1].split("\n  }\n", 1)[0]
    assert "if (edge) edge.before(...rows);" in body
    assert "danger.before(rule, ...rows, rule.cloneNode())" in body


def test_the_undo_list_is_a_menu_of_the_shared_rows_that_escape_closes() -> None:
    panels = (JS / "status-panels.js").read_text(encoding="utf-8")
    body = panels.split("function openUndoHistoryMenu(", 1)[1].split("// One plain-English line", 1)[0]
    assert 'row.className = "nav-history-item"' in body and '"role", "menuitem"' in body
    assert "createElement(\"ul\")" not in body, "a bare list in a menu shell drew bullets"
    assert '"Escape"' in body and "anchorEl.focus(" in body and "rows[0].focus(" in body


def test_a_space_row_marks_what_it_is_and_keeps_its_actions_in_one_menu() -> None:
    js = (JS / "spaces-find.js").read_text(encoding="utf-8")
    body = js.split("function spaceMenuOption(", 1)[1].split("\n}\n", 1)[0]
    assert body.count("kebabMenu(") == 1
    assert "space-option-mark" in body and "hidden from All spaces" in body
