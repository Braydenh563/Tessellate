"""L-ui-modernisation-3122: the Settings page list is one Tab stop; the arrows walk it."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_showing_a_page_leaves_one_stop() -> None:
    text = frontend_text("settings.js")
    assert "const on = button.dataset.section === name;" in text
    assert "button.tabIndex = on ? 0 : -1;" in text


def test_a_filtered_list_keeps_a_stop() -> None:
    text = frontend_text("settings-pane-tools.js")
    assert text.count("oneTabStop(buttons);") == 2
