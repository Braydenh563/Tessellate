"""L-graph-113: the selection bar sat over the top 46px of a fitted map and hid
notes (4 of 60 at 1440x900). The fit already counted its box (`GC_FIT_OVERLAYS`),
but showing it never refitted: the bar is a `.dock`, which the size job reads as
a menu. Its own show and hide now ask for the refit, and with Shift still down
the refit waits for the key, so the map holds still between two Shift-clicks."""

from __future__ import annotations

from tests._js_scope import canvas_text

JS = canvas_text()


def _fn(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start : JS.index("\n  }\n", start)]


def test_showing_or_hiding_the_bar_refits_a_fitted_map() -> None:
    body = _fn("gcSelectionChanged")
    assert 'const was = dock.classList.contains("hidden");' in body
    assert "if (was !== !live.length && s === gcTab) gcRefitForSelection(s, held);" in body


def test_the_refit_waits_for_shift_to_come_up() -> None:
    body = _fn("gcRefitForSelection")
    assert "if (!held) return gcRefitForPanels(s);" in body
    assert 'window.addEventListener("keyup", s.shiftWait);' in body
    assert 'window.removeEventListener("keyup", s.shiftWait);' in body


def test_the_two_shift_gestures_say_the_key_is_down() -> None:
    assert "gcSelectionChanged(s, true);" in JS  # a Shift-click on a note
    assert "gcSelectionChanged(s, event.shiftKey);" in JS  # a lasso let go
