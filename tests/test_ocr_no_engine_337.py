"""L-ui-modernisation-337: with no OCR engine the workspace is not a dead end: type or paste the text by hand."""

from __future__ import annotations

from tests._app_js import frontend_text

TOOLS = frontend_text("library-ocr-tools.js")
EDIT = frontend_text("library-ocr-edit.js")


def test_empty_reading_offers_typing_and_install():
    empty = TOOLS.split("function ocrPaintEmpty(body, hasReading) {")[1].split("function ocrEmptyLine")[0]
    assert "ocrOpenEdit(true)" in empty and "ocr-empty-type" in empty
    assert "ocr-empty-install" in empty and 'revealFeature("extra-row", "rapidocr")' in empty
    # The install button shows only when nothing can read.
    assert empty.index("ocrCan(reader)") < empty.index("ocr-empty-install")


def test_edit_opens_blank_when_typed_and_save_says_so():
    opener = TOOLS.split("function ocrOpenEdit(typed = false) {")[1].split("\n}\n")[0]
    assert "(!typed && !ocrWorkspaceRegions.length)" in opener
    assert "Saved the text you typed." in EDIT and "!ocrWorkspaceRegions.length" in EDIT
