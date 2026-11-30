"""The Library's documents list asks for `limit=50`, never a function's source.

`libraryDocsScroll.page` was the page size and, after a split (0de63553), also
the row thumbnail's function, assigned later, so every first page asked
`/documents?limit=(doc, docPreview) => {...}` and got a 422: the Documents list
stayed empty (deepflows.js, document flow, 2026-11-30).

Reads source text because: the list is drawn by library.js in a browser; the
behaviour is guarded by deepflows.js in the ui-sweeps workflow, and this pins
that the object's keys are each assigned once.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def test_each_key_of_the_documents_scroll_state_is_assigned_once():
    js = frontend_text("library.js")
    keys = re.findall(r"^libraryDocsScroll\.(\w+) = ", js, re.M)
    declared = re.search(r"window\.libraryDocsScroll = \{([^}]*)\}", js).group(1)
    fields = re.findall(r"(\w+):", declared)
    assert len(keys) == len(set(keys)), keys
    assert not set(keys) & set(fields), set(keys) & set(fields)
