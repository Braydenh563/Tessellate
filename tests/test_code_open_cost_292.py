"""Source text: the outline code runs in the browser, and its rule is a call shape (the parse is asked for in 10 ms slices), which a test here can only read.

L-documents-292: opening a large code file must not hold one task for the parse.

The profile of a 5,000-line Python file showed the outline's symbol pass
(`docCodeSymbols`, which asks for the whole tree and runs the parse itself for
up to 50 ms) as the longest task of the open. The outline now parses 10 ms at a
time between timers and walks the tree once it is whole.
"""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_the_outline_waits_for_the_parser_instead_of_running_the_parse() -> None:
    src = (JS / "documents-commands.js").read_text()
    call = "headings = docCodeSymbols(window.CM6, docCmView.state, fileType.ext);"
    assert call in src and "if (docOutlineParsePending()) return;" in src
    before = src.split("function docOutlineParsePending", 1)[1].split("function renderDocOutline", 1)[0]
    assert "ensureSyntaxTree(docCmView.state, docCmView.state.doc.length, 10)" in before
    assert "setTimeout(renderDocOutline" in before
    assert "return true;" in before
