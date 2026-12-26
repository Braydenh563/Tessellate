"""Source text: the toast and the empty line are page JS that needs a browser and a file picker.

Audit b3: the empty line pointed to an Upload "above" that sits below it. Where an upload went is said by
library-add-files.js (test_add_library_files_3342.py)."""
from tests._app_js import with_pieces


def test_the_empty_files_page_does_not_point_above():
    src = with_pieces("library-docs-images.js")
    assert "Upload above" not in src and "or upload one here" in src
