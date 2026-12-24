"""Source text: which menu rows syncDocFileType hides is a line of that
function; the app behaviour was measured in the running page."""
import pathlib

SRC = (pathlib.Path(__file__).resolve().parents[1] / "frontend/js/documents-file-kind.js").read_text()


def test_text_size_spacing_and_toolbar_rows_are_prose_only():
    line = 'for (const id of ["doc-text-size", "doc-line-spacing", "doc-toolbar-mode"]) $(id)?.classList.toggle("hidden", !type.previewable);'
    assert line in SRC
