"""The constellation on a return to the Dashboard (owner, 2026-12-22: "it was the skeleton loader").

Source text: leaving the tab took the canvas down (`stopArt` in `switchTab`), and a return within a minute
redraws nothing (`renderDashboard.fresh`), so the empty holder's shimmer ran for good. Reproduced in a page: one
canvas at first, none on leaving, none six seconds after coming back. The canvas now stays; out of view it stops
drawing by itself (tests/test_dashboard_art_offscreen_1029.py).
"""

from tests._app_js import frontend_text, script_file_text


def test_leaving_the_dashboard_keeps_the_sky():
    app = script_file_text("navigation-tabs.js") + script_file_text("dashboard-widgets.js")
    assert "stopArt()" not in app and "dashArtStop" not in app
    assert "dashArtStop" not in frontend_text("dash-art.js")


def test_a_full_redraw_still_takes_the_old_sky_down_first():
    art = frontend_text("dash-art.js")
    start = art[art.index("function startArt(holder, view = null) {") :]
    assert start.index("stopArt();") < start.index("artInstance = ")
