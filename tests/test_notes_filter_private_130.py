"""L-general-130: the Notes filter does not match a private note by its body."""

from tests._app_js import app_js_text


def test_notes_filter_ignores_private_bodies():
    js = app_js_text()
    assert 'const content = entry.is_private ? "" : (entry.content || "").toLowerCase();' in js
