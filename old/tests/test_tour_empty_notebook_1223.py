"""L-ui-modernisation-3245: a new notebook has no search box, so the Notes tour
dropped that card and counted "3 of 4"."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_your_notes_has_somewhere_to_point_in_an_empty_notebook():
    step = frontend_text("tour-sections.js").split('title: "Your notes"')[1].split("},")[0]
    assert 'or: "#empty-message"' in step
