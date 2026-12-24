"""Source text: the dialog and its pages are measured in the running app by tests/test_print_pages_1222.py, so this pins what a machine without a browser
can still read. L-documents-246: the print dialog shows its choices as they will print, and offers export styles."""
from pathlib import Path

DIALOG = Path("frontend/js/print-dialog.js").read_text(encoding="utf-8")
PAGES = Path("frontend/js/print-pages.js").read_text(encoding="utf-8")


def test_the_dialog_shows_the_pages_its_choices_make():
    """It drew a 128 px outline of a sheet; it shows the pages themselves (the owner, 2026-12-22: "a preview??")."""
    assert "printPages.build(" in DIALOG and "printPages.print(" in DIALOG
    assert 'choice(d, "style", "Style", [["plain", "Plain"], ["report", "Report"], ["academic", "Academic"]])' in DIALOG


def test_the_style_reaches_the_printed_page():
    assert 'style: ["plain", "report", "academic"]' in PAGES
    assert "styleCss(setup.style" in PAGES and "${styleCss(" in PAGES
