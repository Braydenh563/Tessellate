"""Source text: the dialog and its five formats run in the browser (measured in the app: see the CHANGELOG line), so this pins the wiring. L-documents-316."""
from pathlib import Path


def test_the_dialog_chooses_the_format_and_every_entry_point_opens_it():
    export = Path("frontend/js/documents-export.js").read_text(encoding="utf-8")
    ops = Path("frontend/js/documents-export-ops.js").read_text(encoding="utf-8")
    dialog = Path("frontend/js/print-dialog.js").read_text(encoding="utf-8")
    assert 'pick(d, "format", "Format", ' in dialog and 'formats: code ? ["pdf"] : ["pdf", "docx", "html", "md", "txt"]' in export
    for words in ("Print or PDF", "Word", "HTML", "Markdown", "Plain text"):
        assert f'words: "{words}"' in dialog, words
    #: One menu row opens the dialog: the HTML and Word rows did nothing else (audit c2).
    assert ops.count('docExportVia("') == 1 and "docExportHtmlRun.dialog(format)" in ops
    assert "docWordExport()" not in ops and "docExportHtmlRun()" not in ops
    #: The Export submenu's Markdown row is a one-click download (e2e documents.spec.js:64); only the dialog's Markdown choice is a second route.
    assert 'return downloadDocumentExport("export.md", "document.md")' in ops and 'docExportVia("md")' not in ops
    assert "docWordVia(setup)" in export and "docWordExport(setup)" in export and "docExportHtmlRun(false, setup)" in export and "printPages.styleCss(setup?.style" in export
    word = Path("frontend/js/documents-word.js").read_text(encoding="utf-8")
    assert "docWordPage(D, setup)" in word and "docWordStyle(D, setup?.style)" in word
