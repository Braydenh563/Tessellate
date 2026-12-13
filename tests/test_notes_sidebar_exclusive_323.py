"""Source text: the Notes sidebar is one exclusive choice (L-ui-modernisation-323).

Private then All lit both rows (the query stayed in the box); All clears every sidebar filter.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_sidebar_picks_drop_the_query_rows() -> None:
    js = frontend_text("notes-sidebar.js")
    assert 'const SIDEBAR_QUERIES = ["tag:meeting", "is:private"]' in js
    pick = js.split("function sidebarPickCategory(category) {", 1)[1].split("}", 1)[0]
    assert "clearSidebarQuery(!category)" in pick
    toggle = js.split("drawSidebar.toggleFilter = (drafts) => () => {", 1)[1].split("\n", 2)[1]
    assert "clearSidebarQuery(false)" in toggle


def test_one_current_row_for_every_query_row() -> None:
    js = frontend_text("notes-sidebar.js")
    assert "!SIDEBAR_QUERIES.includes(noteSearch)) markSidebarRowCurrent(li)" in js
