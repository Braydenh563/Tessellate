"""The Library's Documents tab asks `/documents?limit=<page>`: the scroll
state's `page` is the page size, a number. A thumbnail helper once took the
same key, so the request sent the function's source and got a 422 (smoke on
wc-arch-rest, 2026-11-30). Reads source text because the helper and the
request live in two carved files whose load order decides the bug."""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def test_nothing_assigns_a_function_to_the_page_size():
    text = frontend_text("library-skills-docs.js") + frontend_text("library-docs-images.js")
    assert re.search(r"libraryDocsScroll = \{ page: \d+", text)
    assert not re.search(r"libraryDocsScroll\.page\s*=", text)
    assert "libraryDocsScroll.thumb(doc, docPreview)" in text
