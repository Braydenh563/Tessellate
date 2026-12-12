"""The attach accept list waits for its script to load (L-chat-553).

Source text: "Offline: wiring.js sets the attach accept list after
lazyScript(attach-accept.js) resolves, and logs "ATTACH_ACCEPT is not defined"
when that script could not load; guard it."
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_accept_list_is_set_only_after_a_load_that_worked():
    js = frontend_text("js/wiring.js")
    assert 'lazyScript("/js/attach-accept.js").then((ok) => { if (ok) $("chat-image-input").accept = ATTACH_ACCEPT; })' in js
    assert 'lazyScript("/js/attach-accept.js").then(() =>' not in js


def test_lazy_script_resolves_false_on_a_failed_load():
    assert "resolve(false)" in frontend_text("js/app.js")
