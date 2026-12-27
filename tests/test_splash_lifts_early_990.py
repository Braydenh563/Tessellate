"""L-general-990: at a large notebook the opening curtain lifts after the first
page of notes and the dashboard catches up when the last page lands, not
after the whole list (the owner's call on L-general-765)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_big_notebook_names_its_first_page_for_the_curtain():
    js = frontend_text("notes-list-load.js")
    assert "const entriesEarly = { at: 1200," in js
    assert "function entriesFirstPage(whole)" in js
    # Resolved after the first page only when the total is past the threshold, and always when the load ends.
    assert "total > entriesEarly.at" in js
    assert "entriesEarly.resolve()" in js


def test_the_boot_waits_for_the_first_page_not_the_whole_list():
    app = frontend_text("app.js")
    assert "entriesFirstPage(entriesReady).then(" in app


def test_the_dashboard_catches_up_when_the_last_page_lands():
    js = frontend_text("notes-list-load.js")
    assert "entriesEarly.lifted" in js
    tail = js[js.index("entriesComplete = true;") :]
    assert "renderDashboard.grown()" in tail[:600]


def test_the_rest_of_a_big_notebook_waits_for_the_curtain():
    """Source text: the order is a race between the server and the page. Fetched beside the dashboard's
    reads, the other pages held the curtain 1.77 s at 2,000 notes against 1.26 s held back."""
    js = frontend_text("notes-list-load.js")
    loop = js[js.index("while (offset < total)") : js.index("const response = await api(")]
    assert "if (!first) await notesListIdle(entriesEarly.lifted);" in loop
    assert "if (curtained) await new Promise((go) => pageArrives.after(go));" in js
