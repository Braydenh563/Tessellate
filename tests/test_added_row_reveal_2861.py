"""L-ui-modernisation-2861: a row just added is brought into view with a row of room, by one helper
(`nearestScrollParent.added`, the row-room recipe), in every list that adds a row."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_one_helper_focuses_and_reveals():
    settings = frontend_text("settings.js")
    assert "nearestScrollParent.added = function" in settings
    assert "nearestScrollParent.reveal(row)" in settings.split("nearestScrollParent.added = function")[1].split("\n};")[0]


def test_every_add_row_list_uses_it():
    for name in ("contacts.js", "note-properties.js", "goals-view.js", "tasks-view.js", "documents-csvgrid.js"):
        assert "nearestScrollParent.added(" in frontend_text(name), name
    #: A type's fields are rows added too; a table row in the editor is brought in by the caret moving into it.
    assert "view.dispatch({ selection: { anchor, head }, scrollIntoView: true })" in frontend_text("documents-surface.js")
