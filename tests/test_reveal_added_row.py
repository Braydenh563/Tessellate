"""Source text: which add handlers call the one reveal helper is wiring only a long list in a browser shows.

L-ui-modernisation-2861, the owner 2026-12-21: a newly added row is brought into view in every add-row list.
"""

from __future__ import annotations

import pytest

from tests._app_js import frontend_text


def test_one_helper_focuses_and_reveals():
    """Source text: one definition, so no list keeps its own copy."""
    assert "nearestScrollParent.revealAdded = function" in frontend_text("settings.js")


@pytest.mark.parametrize(
    "name",
    ["contacts.js", "note-properties.js", "documents-props.js", "documents-csvgrid.js", "goals-view.js", "tasks-view.js"],
)
def test_every_add_row_list_uses_it(name):
    """Source text: each file that adds a row calls the helper."""
    assert "nearestScrollParent.revealAdded(" in frontend_text(name)
