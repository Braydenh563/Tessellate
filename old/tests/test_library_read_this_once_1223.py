"""L-ui-modernisation-3255: "Read this" stands once, on the row, and the row's menu calls it the same."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_pane_does_not_repeat_the_offer():
    assert "Read this" not in frontend_text("file-preview.js")


def test_the_menu_names_it_as_the_row_does():
    text = frontend_text("library.js")
    assert 'label: image._isImage ? "ph:arrows-out Open full size" : wordCount(mediaReading(image)) ? "ph:book-open-text Open reader" : "ph:scan Read this",' in text
