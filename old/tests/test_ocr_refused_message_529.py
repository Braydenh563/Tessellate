"""Source text: the refused press is client-only wiring; the sweep drives it.

A Read that cannot run says why on the page, not only in a toast (L529).

Found driving the OCR workspace: on a PDF page with no reader, Read's press went
through `ocrRefusedPress`, which only toasted, so `#ocr-message` stayed empty
while a picture's press wrote it (ocr717.js "a read that cannot run says what
to do", 1440 and 390).
"""
from tests._app_js import frontend_text

# library.js is fetched with the Library, after the boot scripts app_js_text reads.


def _body(name: str) -> str:
    js = frontend_text("library.js")
    start = js.index(f"function {name}(")
    end = js.index("\n}\n", start)
    return js[start:end]


def test_a_refused_read_writes_the_message_line():
    body = _body("ocrRefusedPress")
    #: Written through the line's one writer, `ocrSay`, since 2026-12-22. Only the empty page that
    #: names the missing reader itself (its Install button) stands in for the line.
    assert 'ocrSay(button.title, "warn")' in body, body
    assert "ocr-empty-install" in body, body
    say = frontend_text("library-ocr-text.js").split("function ocrSay(")[1].split("\n  }\n")[0]
    assert '$("ocr-message")' in say and "hidden" in say, say
