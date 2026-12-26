"""Decision 21 (UI_MODERNISATION 13.3, L-ui-modernisation-300): three
notification channels, the toast (transient, six seconds), the undo bar
(actionable) and the panel (history); the server-down banner is a toast whose
keep is that it never times out."""
import re

from tests._app_js import frontend_text


def _status():
    return frontend_text("status.js")


def test_a_plain_toast_lives_six_seconds_from_one_constant():
    js = _status()
    assert "const TOAST_LIFE_MS = 6000;" in js
    assert "5500" not in js, "a toast life written as a literal, not TOAST_LIFE_MS"
    #: A plain toast (`toast.life`), one that finished its work and one let go of (`toast-place.js`) all read the constant.
    assert js.count("TOAST_LIFE_MS") >= 3 and "TOAST_LIFE_MS" in frontend_text("toast-place.js")
    assert "6000" not in js.replace("const TOAST_LIFE_MS = 6000;", "").replace("60000", ""), "a second copy of the six seconds"


def test_the_server_down_banner_is_a_kept_toast():
    js = _status()
    body = js[js.index("function showServerDownBanner("):][:1200]
    assert 'className = "toast error server-down-toast"' in body
    assert "toastCloseButton(note, null)" in body, "the banner starts no timer"
    assert "toastStack(" in body


def test_the_undo_bar_and_the_panel_are_the_other_two():
    js = _status()
    assert re.search(r"function renderUndoBar\(", js)
    assert "notif-panel" in (frontend_text("notifications.js") + js)
