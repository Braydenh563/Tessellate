"""Source text: the dialog and its five formats run in the browser (measured in the app: see the CHANGELOG line), so this pins the wiring. L-documents-316."""
from pathlib import Path


def test_the_dialog_chooses_the_format_and_every_entry_point_opens_it():
    export = Path("frontend/js/documents-export.js").read_text(encoding="utf-8")
    ops = Path("frontend/js/documents-export-ops.js").read_text(encoding="utf-8")
    assert 'seg("Format", "format", [["pdf", "PDF"], ["docx", "Word"], ["html", "HTML"], ["md", "Markdown"], ["txt", "Plain text"]])' in export
    assert ops.count('docExportVia("') == 4 and "docExportHtmlRun.dialog(format)" in ops
    assert "docWordExport()" not in ops and "docExportHtmlRun()" not in ops and 'downloadDocumentExport("export.md"' not in ops
    assert "downloadDocumentExport.wordVia(setup)" in export and "docWordExport(setup)" in ops and "docExportHtmlRun(false, setup)" in export and "docPrintSetupRead.styleCss(setup?.style" in export
    word = Path("frontend/js/documents-word.js").read_text(encoding="utf-8")
    assert "docWordPage(D, setup)" in word and "default: docWordStyle(D, setup?.style)" in word
