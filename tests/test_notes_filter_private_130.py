"""Source text: the Notes filter runs in the browser, so the private-body rule is asserted on the script (L-general-130)."""

from tests._app_js import app_js_text


def test_notes_filter_ignores_private_bodies():
    js = app_js_text()
    assert 'const content = entry.is_private ? "" : (entry.content || "").toLowerCase();' in js
