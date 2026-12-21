"""Source text: the dialog's sheet needs the running app to measure, so this pins the source. L-documents-246: the print dialog shows a live sheet and offers export styles (measured in the app: Letter portrait
128x165 px, landscape 176x136, wide margins narrow the text 149 to 139, numbers off empties head and foot)."""
from pathlib import Path

EXPORT = Path("frontend/js/documents-export.js").read_text(encoding="utf-8")
PRINT = Path("frontend/js/documents-print.js").read_text(encoding="utf-8")


def test_the_dialog_paints_a_sheet_from_its_choices():
    assert "function paintSheet()" in EXPORT
    assert EXPORT.count("paintSheet();") >= 3
    assert 'seg("Style", "style", [["plain", "Plain"], ["report", "Report"], ["academic", "Academic"]])' in EXPORT


def test_the_style_reaches_the_print_sheet():
    assert "const DOC_PRINT_STYLES = {" in PRINT
    assert "${DOC_PRINT_STYLES[setup.style] || \"\"}" in PRINT
    assert 'style: DOC_PRINT_STYLES[saved.style] ? saved.style : "plain"' in PRINT
