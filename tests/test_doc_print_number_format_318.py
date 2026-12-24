"""Source text: the export dialog's number format and its output format were one `setup.format` key.

Blind test 2026-12-21 (L-documents-318): every export through the dialog threw as it drew its preview ("reading 'sample'"), because
`format` held "pdf", "docx" or "html" and the sheet read it as a page-number format. The number format is its own key, so it is
also saved (the save drops `format`, the one-export choice).
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
PAGES = (JS / "print-pages.js").read_text(encoding="utf-8")
DIALOG = (JS / "print-dialog.js").read_text(encoding="utf-8")


def test_the_number_format_has_its_own_key():
    assert 'numberFormat: ["of", "1", "i", "a"]' in PAGES
    assert "FORMATS[setup.numberFormat]" in PAGES and "setup.format" not in PAGES


def test_the_dialog_chooses_one_and_never_reads_the_file_format_as_the_other():
    assert '"numberFormat", "Number format"' in DIALOG
    assert "FORMATS[setup.format]" not in DIALOG and "FORMATS[d.setup.format]" not in DIALOG
