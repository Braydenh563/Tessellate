"""Source text: the timing and layout this pins are measured in a browser (the 4x CPU numbers are on the row), and pytest has none, so these pin the script that gives them.

L-general-520: a dashboard that is not on screen draws nothing and asks for nothing."""
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "frontend/js/dashboard-widgets.js").read_text()


def test_render_stops_when_the_tab_is_hidden_before_any_widget_is_asked_for():
    body = JS.split("async function renderDashboard(", 1)[1]
    assert "renderDashboard.away()" in body
    assert body.index("renderDashboard.away()") < body.index("renderDashboardGreeting()")


def test_the_widget_loop_checks_between_slices():
    loop = JS[JS.index("for (const name of layout.order)"):JS.index("mountWidgetBody(widget, body)")]
    assert "renderDashboard.away()" in loop
    assert loop.index("dashYield()") < loop.index("renderDashboard.away()")


def test_away_reads_the_tab_page_class():
    line = next(ln for ln in JS.splitlines() if ln.startswith("renderDashboard.away ="))
    assert '"tab-dashboard"' in line and '"hidden"' in line


def test_coming_back_still_draws():
    nav = (Path(__file__).resolve().parent.parent / "frontend/js/navigation-tabs.js").read_text()
    assert 'renderDashboard({ refresh: true })' in nav
