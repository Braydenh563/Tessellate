"""Source text: the toast and the empty line are page JS that needs a browser and a file picker.

Audit b3: a picture uploaded from Files said "Uploaded." while the list said no files, and the
empty line pointed to an Upload "above" that sits below it."""
from tests._app_js import with_pieces


def test_an_upload_that_lands_on_the_other_tab_says_where():
    assert "renderLibraryImagesGallery.said(taken)" in with_pieces("library-selectbars.js")
    src = with_pieces("library.js")
    assert "under ${other}." in src and '"Open"' in src


def test_the_empty_files_page_does_not_point_above():
    src = with_pieces("library-docs-images.js")
    assert "Upload above" not in src and "or upload one here" in src
