"""Source text: the hold and the page-hide write are browser events, so these read the source that wires them.

The ui_state backup is held and written once, or when the page hides (L-general-164)."""

from __future__ import annotations

from tests._app_js import app_js_text

JS = app_js_text()


def test_hold_is_long_and_a_hidden_page_flushes():
    """Hold is long and a hidden page flushes: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    assert "setTimeout(flushUiState, saveUiState.soon ? 400 : 15000)" in JS
    assert "if (document.hidden && uiStateSaveTimer)" in JS
    assert "}, 800);" not in JS.split("function saveUiState(", 1)[1][:400]
