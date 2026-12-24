"""L-whiteboard-140: the board sidebar's Library is valid ARIA and sits under a heading.

axe on `#library-view-whiteboard` with the sidebar open reported a critical
`aria-required-children` (a `role="listbox"` whose children were `<details>` and `<summary>`
fold heads, not options) and a moderate `heading-order` (the sidebar's `<h3>` straight under
the page's `<h1>`). Each fold's grid is the listbox now, with its tiles as its options, inside
a named group; the canvas view opens with its own `<h2>`. Measured by p140.js (axe 4): 1
critical and 1 moderate before, neither after.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text, index_html_text


def test_the_library_list_is_a_group_and_not_a_listbox_of_fold_heads() -> None:
    tag = re.search(r'<div id="wb-lib-list"[^>]*>', index_html_text())
    assert tag, "the Library list is gone"
    assert 'role="group"' in tag.group(0) and 'aria-label="Library"' in tag.group(0), tag.group(0)
    assert "listbox" not in tag.group(0)


def test_each_folds_grid_is_the_listbox_its_tiles_are_options_of() -> None:
    text = frontend_text("whiteboard-library.js")
    group = re.search(r"^function wbLibGroup\(.*?^}\n", text, re.MULTILINE | re.DOTALL)
    assert group
    body = group.group(0)
    #: Given with the tiles: a fold that holds only a note (a set not fetched yet) is no listbox.
    fill = re.search(r"const fill = \(\) => \{(.*?)\n  \};", body, re.DOTALL)
    assert fill and 'grid.setAttribute("role", "listbox")' in fill.group(1), body
    assert 'setAttribute("role", "group")' not in body
    assert 'tile.setAttribute("role", "option")' in text


def test_the_roving_tab_stop_is_the_only_focus_model() -> None:
    """The focused tile is the active one: `aria-activedescendant` on a list that never holds
    focus named a second, unused model."""
    text = frontend_text("whiteboard-library.js")
    active = re.search(r"^function wbLibSetActive\(.*?^}\n", text, re.MULTILINE | re.DOTALL)
    assert active and "aria-activedescendant" not in active.group(0)
    assert "tile.tabIndex = 0" in active.group(0)


def test_the_canvas_view_has_a_heading_above_the_sidebars() -> None:
    html = index_html_text()
    view = html[html.index('<div id="wb-canvas-view"') :]
    h2 = view.find('<h2 id="wb-canvas-heading" class="visually-hidden">')
    h3 = view.find('<h3 id="wb-sidebar-title"')
    assert 0 < h2 < h3, (h2, h3)
    count = re.search(r"^function wbSyncBoardCount\(.*?^}\n", frontend_text("whiteboard-boards.js"), re.MULTILINE | re.DOTALL)
    assert count and 'getElementById("wb-canvas-heading")' in count.group(0)
