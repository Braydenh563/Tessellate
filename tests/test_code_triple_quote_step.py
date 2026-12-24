"""Source text: the typing runs in CodeMirror in a browser, checked there (L-documents-1550).

L-documents-1550: typing a closing triple quote steps over the auto-inserted ones (Python, any triple-quote file)."""

from pathlib import Path

CODE = Path("frontend/js/documents-code.js").read_text()
INDENT = Path("frontend/js/documents-code-css.js").read_text()  # docIndent is folded in here


def test_a_triple_quote_input_handler_runs_before_close_brackets() -> None:
    assert "tripleQuoteStep(CM) {" in INDENT
    assert CODE.index("docIndent.tripleQuoteStep(CM)") < CODE.index("CM.autocomplete.closeBrackets(),")


def test_it_steps_over_only_three_matching_quotes_after_the_caret() -> None:
    body = INDENT[INDENT.index("tripleQuoteStep(CM) {"):]
    assert "ch.repeat(3)" in body and "% 2 !== 1" in body
    assert "selection: { anchor: from + 1 }" in body
