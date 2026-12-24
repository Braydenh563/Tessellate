"""Source text: Notes sidebar rows have a role (L-ui-modernisation-327)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_rows_are_tree_items_in_a_named_tree() -> None:
    view = frontend_text("notes-list-view-late.js")
    assert 'li.setAttribute("role", "treeitem");' in view.split("function wireSidebarRowKeys(li) {", 1)[1][:600]
    side = frontend_text("notes-sidebar.js")
    assert 'ul.setAttribute("role", "tree");' in side
    assert 'ul.setAttribute("aria-label", "Notes filters and categories");' in side
