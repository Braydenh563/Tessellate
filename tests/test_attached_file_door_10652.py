"""Source text: opening a note's own file needs a browser, so the door's wiring is what a test can see (L-general-10652).

The file door went through `openLibraryItem`, which opens a file with `openThing`, which is this door: a loop that
asked `/library` without end and opened nothing."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_an_attached_file_opens_in_the_viewer_not_back_through_the_library() -> None:
    door = frontend_text("citation-peek.js").split("function itemDoor", 1)[1].split("//:", 2)
    body = "".join(door)[:700]
    assert 'word === "file" && item) return () => openLightbox(' in body


def test_a_library_row_for_an_attached_picture_is_addressed_as_a_file() -> None:
    """The Library's rows say `source: "attachment"`; addressed as an image it was looked for among uploads and called gone."""
    assert 'ROUTE_SOURCE_KINDS = { attachment: "file",' in frontend_text("router.js")
