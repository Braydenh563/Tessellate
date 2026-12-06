"""L-ui-modernisation-341: an informational toast is replaced by the next one and dropped on a tab change."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_info_toast_replaced_and_dropped_on_tab_change():
    status = frontend_text("status.js")
    assert "function toastDropInfo(" in status
    assert "if (info) toastDropInfo(box);" in status
    assert "note.toastInfo = info;" in status
    assert "toastDropInfo();" in frontend_text("navigation-tabs.js")
