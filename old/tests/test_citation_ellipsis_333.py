"""Source text: the citation mark is placed in the browser's DOM, after the punctuation that closes a sentence; the
closing set is read here. L-chat-333: “Mossy looked a bit brown four²…” put the mark inside a clipped name."""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def test_an_ellipsis_and_a_closing_quote_close_a_sentence_before_its_mark():
    closing = re.search(r"const CITATION_CLOSING = /\[(.*?)\]/\n", app_js_text())
    assert closing and "…" in closing.group(1) and "”" in closing.group(1), closing
