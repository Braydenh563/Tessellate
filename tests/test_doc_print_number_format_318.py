"""Source text: the export dialog's number format and its output format were one `setup.format` key.

Blind test 2026-12-21 (L-documents-318): every export through the dialog threw at `paintSheet`
("reading 'sample'"), because `format` held "pdf", "docx" or "html" and the sheet read it as a page-number
format. The number format is its own key, so it is also saved (the save drops `format`, the one-export choice).
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
PRINT = (JS / "documents-print.js").read_text(encoding="utf-8")
EXPORT = (JS / "documents-export.js").read_text(encoding="utf-8")


def test_the_number_format_has_its_own_key():
    assert "numberFormat: DOC_PRINT_FORMATS[saved.numberFormat] ? saved.numberFormat : \"of\"" in PRINT
    assert "DOC_PRINT_FORMATS[setup.numberFormat]" in PRINT
    assert "setup.numberFormat = select.value" in PRINT
    assert "setup.format" not in PRINT


def test_the_preview_sheet_reads_the_number_format():
    assert "docPrintExtraControls.formats[setup.numberFormat].sample" in EXPORT
    assert "formats[setup.format]" not in EXPORT
