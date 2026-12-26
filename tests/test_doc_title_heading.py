"""Source text: a title typed as a markdown heading ("# Trip plan") kept its hash in the name everywhere."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_heading_mark_is_taken_off_a_title() -> None:
    source = frontend_text("documents-save.js")
    handler = source[source.index('$("doc-title").addEventListener("change"') :][:600]
    assert "#{1,6}" in handler and "markDocDirty()" in handler
