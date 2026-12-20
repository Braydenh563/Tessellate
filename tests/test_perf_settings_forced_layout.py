"""Forced layout in Settings, menus and the shell (perf rows of 2026-12-20, source shape).

Each test pins the cause of one measured forced layout, not the number: the number is in the LEDGER row.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def _body(src: str, head: str) -> str:
    start = src.index(head)
    return src[start : src.index("\nfunction ", start + 10)]


def test_reset_appearance_does_not_redraw_the_dashboard_mark_or_read_layout_in_the_click():
    # L-general-564: Reset forced 205 to 585ms of layout at 4x. applyDashDensity redrew the hero logo on every
    # Appearance write (a style read of the accent, then a p5 rebuild); the toast's rect read came after 40 pref writes.
    dash = frontend_text("dashboard.js")
    body = dash[dash.index("function applyDashDensity(") :]
    body = body[: body.index("\n}\n")]
    assert "paintDashEmblem.drawnFor !== paintDashEmblem.key()" in body
    assert "paintDashEmblem.drawnFor = paintDashEmblem.key();" in dash
    reset = _body(frontend_text("settings-appearance.js"), "function resetAppearance()")
    assert 'afterFrames(() => toast("Appearance reset to defaults."));' in reset
    assert "\n    toast(" not in reset
