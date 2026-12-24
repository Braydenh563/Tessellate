"""Source text: the reader workspace needs OCR engines a test run lacks (measured in the app instead). L-general-883: with no reader the OCR workspace says so once, and the result actions are off until there is text."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "ocr-lazy.css"


def test_the_top_banner_is_only_for_an_install_pressed_here() -> None:
    text = (JS / "library-ocr-readers.js").read_text()
    assert 'extraNoticeMount(ocrHead, "rapidocr", { fresh: true, needed: false })' in text


def test_the_not_read_yet_line_is_hidden_while_no_reader_exists() -> None:
    #: One empty page since 2026-12-22: with no reader it names that, and never says "Nothing read yet" beside it.
    text = (JS / "library-ocr-tools.js").read_text()
    state = text[text.index("function ocrEmptyState(") :]
    state = state[: state.index("\n  }\n")]
    assert state.index('if (!ocrCan("any"))') < state.index("No reader is installed") < state.index("Nothing read yet")
    assert 'if (reader === "any")' in (JS / "library-ocr-readers.js").read_text()


def test_copy_ask_and_save_follow_whether_anything_was_read() -> None:
    #: They are not there at all until some page has been read; they stood greyed out before.
    text = (JS / "library-ocr-actions.js").read_text()
    assert 'for (const id of ["ocr-copy-all", "ocr-to-chat", "ocr-save-split"]) $(id)?.classList.toggle("hidden", !any);' in text
    assert "Read the page first." in text
    css = CSS.read_text()
    assert '#ocr-read-page[aria-disabled="true"]' in css and '#ocr-to-note)[aria-disabled="true"]' in css
