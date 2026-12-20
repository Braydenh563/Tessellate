"""L-general-990: at a large notebook the opening curtain lifts after the first
page of notes and the dashboard is drawn again when the last page lands, not
after the whole list (the owner's call on L-general-765)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_big_notebook_names_its_first_page_for_the_curtain():
    js = frontend_text("notes-list-load.js")
    assert "const ENTRIES_EARLY_LIFT_AT = 1200;" in js
    assert "function entriesFirstPage(whole)" in js
    # Resolved after the first page only when the total is past the threshold, and always when the load ends.
    assert "total > ENTRIES_EARLY_LIFT_AT" in js
    assert "entriesFirst.resolve()" in js


def test_the_boot_waits_for_the_first_page_not_the_whole_list():
    app = frontend_text("app.js")
    assert "entriesFirstPage(entriesReady).then(" in app


def test_the_dashboard_is_drawn_again_when_the_last_page_lands():
    js = frontend_text("notes-list-load.js")
    assert "entriesLiftedEarly" in js
    tail = js[js.index("entriesComplete = true;") :]
    assert "renderDashboard()" in tail[:600]
