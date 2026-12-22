"""Source text: the preview pane beside the Files list is app JS and CSS, which pytest cannot run.

Library, Files (the owner, 2026-12-22: "a lot of empty space in some pages"): with three files 83% of the page was
bare at 2000x1050, about 1000px of it inside each row. A wide window now has the pointed-at file at the list's right."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text, frontend_text

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "css" / "file-preview-lazy.css").read_text(encoding="utf-8")


def test_the_pane_loads_after_the_list_and_only_for_files():
    assert 'LAZY_MODULES.filePreview = ["/css/file-preview-lazy.css", "/js/side-pane.js", "/js/file-preview.js"];' in app_js_text()
    view = frontend_text("library-docs-images.js")
    assert 'if (files) setTimeout(() => ensureModule("filePreview"), 0);' in view
    assert "filterLibraryImagesGallery.drawn?.(images);" in frontend_text("library.js")


def test_the_pane_follows_the_row_and_a_click_still_opens_the_reader():
    """A press on a row opens the reader (the owner, 2026-09-09), so the pane follows focus and a resting pointer."""
    js = frontend_text("file-preview.js")
    assert 'addEventListener("focusin"' in js and 'addEventListener("pointerover"' in js
    assert 'grid.addEventListener("click"' not in js
    assert "openOcrWorkspace(" in js and "mediaReading(" in js and "filterLibraryImagesGallery.use" in js
    assert "innerHTML" not in js


def test_the_pane_is_for_a_wide_window_with_a_pointer():
    #: The pane's own sheet has no width of its own since Bookmarks and Contacts share it (side-pane.js, 2026-12-22): each
    #: list's column rule is in library-lazy.css, and the pane shows by the window its page names.
    wide = "@media (min-width: 1100px) and (hover: hover)"
    assert '"(min-width: 1100px) and (hover: hover)"' in frontend_text("file-preview.js")
