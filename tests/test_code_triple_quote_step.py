"""L-documents-1550: typing a closing triple quote steps over the auto-inserted ones (Python, any triple-quote file)."""

from pathlib import Path

CODE = Path("frontend/js/documents-code.js").read_text()


def test_a_triple_quote_input_handler_runs_before_close_brackets() -> None:
    assert "function docTripleQuoteStep(" in CODE
    assert CODE.index("docTripleQuoteStepExt(CM)") < CODE.index("CM.autocomplete.closeBrackets(),")


def test_it_steps_over_only_three_matching_quotes_after_the_caret() -> None:
    body = CODE[CODE.index("function docTripleQuoteStep("):]
    body = body[: body.index("\n}\n")]
    assert "ch.repeat(3)" in body and "triples % 2 !== 1" in body
    assert "selection: { anchor: from + 1 }" in body
