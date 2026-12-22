"""The dashboard's layout: focus, quick presses and a save that fails (bug hunt, 2026-12-22)."""

from tests._app_js import frontend_text

WIDGETS = frontend_text("dashboard-widgets.js")
DASH = frontend_text("dashboard.js")


def _fn(source: str, start: str) -> str:
    at = source.index(start)
    return source[at : source.index("\n}\n", at)]


def test_a_press_in_the_widget_list_keeps_the_focus_in_it():
    """The list is rebuilt after each press, which dropped the focus to the page."""
    body = _fn(WIDGETS, "function renderDashWidgetsList(")
    assert body.index("renderDashboard.keepRow(container)") < body.index("container.replaceChildren()") < body.index("back();")


def test_edit_mode_waits_for_the_grid_before_it_gives_the_focus_back():
    """`.dash-filling` is `visibility: hidden`: a focus sent 60 ms on went nowhere."""
    at = WIDGETS.index("renderDashboard.andFocus = async")
    body = WIDGETS[at : WIDGETS.index("\n};", at)]
    assert body.index("await renderDashboard()") < body.index("await window.dashSettled") < body.index(".focus(")
    head = WIDGETS[WIDGETS.index("renderDashboard.head = ") : WIDGETS.index("renderDashboard.keepRow = (")]
    assert head.count("renderDashboard.andFocus(name") == 4
    assert ".kebab-opener`)?.focus()" not in head


def test_quick_presses_each_start_from_the_one_before():
    """Three adds in a row kept only the last: each read the layout before the others were saved."""
    body = _fn(DASH, "async function saveDashLayout(")
    assert body.index("prefsCache = { ...prefsCache, dashboard_layout: layout }") < body.index("await sent.")
    assert "saveDashLayout.last" in body


def test_a_layout_that_was_not_saved_says_so_and_goes_back():
    body = _fn(DASH, "async function saveDashLayout(")
    assert 'sent.catch((error) => void toast(voiceLine("failed", "save the layout", ' in body
    assert "prefsCache = saved || { ...prefsCache, dashboard_layout: before };" in body
