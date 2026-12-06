"""Source text: toasts live in a browser; this pins the rule.

L-ui-modernisation-341: an informational toast is replaced by the next one and dropped on a tab change."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_info_toast_replaced_and_dropped_on_tab_change():
    status = frontend_text("status.js")
    assert "function infoOff(" in status
    assert 'isError = "";' in status and 'infoOff();' in status
    assert 'note.info = isError === "";' in status
    assert "infoOff();" in frontend_text("navigation-tabs.js")
