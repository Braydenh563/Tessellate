"""Bug hunt 2026-12-22: Enter in the word-goal box did nothing, where every other one-field dialog takes it."""

from __future__ import annotations

from tests._app_js import documents_text


def test_enter_sets_the_goal_and_does_not_press_the_button_the_focus_returns_to():
    source = documents_text()
    start = source.index('$("doc-word-goal-input").addEventListener("keydown"')
    line = source[start : source.index("\n", start)]
    assert 'event.key === "Enter"' in line and '$("doc-word-goal-submit").click()' in line
    assert line.index("event.preventDefault()") < line.index(".click()")
