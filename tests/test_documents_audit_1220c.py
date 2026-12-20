"""Source text for the prose editor's 1220 audit rows (L-documents-277 and the rows after it).

The behaviour is measured in the running app; these hold the wiring a browser-less run can see.
"""
from __future__ import annotations

from tests._app_js import documents_text

DOCS = documents_text()


def _body(name: str) -> str:
    at = DOCS.index(f"function {name}(")
    return DOCS[at : DOCS.index("\n}\n", at)]


def test_ctrl_h_puts_the_caret_in_find_with_the_replace_row_shown():
    #: L-documents-277: typing the term is the first thing anyone does; it went into "Replace with".
    body = _body("docOpenReplace")
    assert "toggleDocFindBar(true)" in body
    assert "input[name=search]" in body and "input[name=replace]" not in body
