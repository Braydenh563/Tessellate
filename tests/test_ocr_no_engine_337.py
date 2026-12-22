"""L-ui-modernisation-337: with no OCR engine the workspace is not a dead end: type or paste the text by hand."""

from __future__ import annotations

from tests._app_js import frontend_text

TOOLS = frontend_text("library-ocr-tools.js")


def test_empty_reading_offers_typing_and_install():
    empty = TOOLS.split("function ocrPaintEmpty(body = ocrUi.reading.body, read = false) {")[1].split("\n}\n")[0]
    assert "ocrOpenEdit(true)" in empty and "ocr-empty-type" in empty
    assert "ocr-empty-install" in empty and 'revealFeature("extra-row", "rapidocr")' in empty
    # The install button shows only when nothing can read.
    assert empty.index('if (!ocrCan("any"))') < empty.index("ocr-empty-install")


def test_edit_opens_blank_when_typed_and_save_says_so():
    opener = TOOLS.split("function ocrOpenEdit(typed = false) {")[1].split("\n}\n")[0]
    assert "(!typed && !ocrPageRegions().length)" in opener
    #: The box saves through the one correction path, which says where in the line over the text.
    save = frontend_text("library-ocr-correct.js").split("async function ocrSaveWhole(text) {")[1].split("\n  }\n")[0]
    assert "{ text }" in save and "mine.length &&" in save, "typed text with no sections to match is the whole page"
