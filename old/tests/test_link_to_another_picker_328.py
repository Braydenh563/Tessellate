"""Source text: "Link to another" opens the note picker (L-ui-modernisation-328).

The toast told people to click a Link button that no card has.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_link_to_another_opens_the_picker_not_a_toast() -> None:
    js = frontend_text("note-panels.js")
    assert "Now click Link on the entry" not in js
    assert "if (!picked) return linkToPicked(entry);" in js
    body = js.split("async function linkToPicked(entry) {", 1)[1].split("function beginOrCompleteLink", 1)[0]
    assert 'pickLibraryItemDialog("Link to which note?"' in body
    assert "exclude: new Set([entry.id])" in body
    assert "beginOrCompleteLink(other)" in body
