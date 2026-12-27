"""The Files list offers the reader only for what it can show (ledger 14052).

A zip offered "Read this", and the reader it opened could only answer 415."""

from __future__ import annotations

from tests._js_run import function, run

SOURCE = "\n".join(function("library-docs-images.js", name) for name in ("ocrIsPdf", "ocrIsTextFile", "ocrCanOpen"))
STANDS = "const OCR_TEXT_SUFFIXES = /\\.(txt|md|csv|docx)$/i;"


def test_a_picture_a_pdf_and_text_open_and_a_zip_does_not():
    rows = "[{_isImage:true}, {original_name:'a.PDF'}, {original_name:'a.csv'}, {original_name:'a.bin', mime:'text/plain'}, {original_name:'a.zip'}, {original_name:'a.xlsx'}]"
    assert run(SOURCE, STANDS, f"return {rows}.map(ocrCanOpen);") == [True, True, True, True, False, False]


def test_the_row_button_and_menu_use_that_answer():
    """Source text: the row and its menu are DOM builders with no seam, and the sweep above measured them."""
    from tests._app_js import frontend_text

    js = frontend_text("library.js")
    assert "...(words || ocrCanOpen(image) ? [read] : [])" in js
    assert "...(ocrCanOpen(image)\n        ? [" in js
