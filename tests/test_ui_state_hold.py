"""The ui_state backup is held and written once, or when the page hides (L-general-164)."""

from __future__ import annotations

from tests._app_js import app_js_text

JS = app_js_text()


def test_hold_is_long_and_a_hidden_page_flushes():
    assert "const UI_STATE_HOLD_MS = 15000;" in JS
    assert "setTimeout(flushUiState, UI_STATE_HOLD_MS)" in JS
    assert "if (document.hidden && uiStateSaveTimer)" in JS
    assert "}, 800);" not in JS.split("function saveUiState()", 1)[1][:400]
