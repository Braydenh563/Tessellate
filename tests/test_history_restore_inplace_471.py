"""L-general-471: putting a version back from History went through flashEntry, which resets the notes
filter, category and Favourites. The card is redrawn in place; only an off-screen note is jumped to."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_restoring_a_version_redraws_the_card_and_keeps_the_view():
    js = frontend_text("note-history.js")
    show = js[js.index("const show = async () => {") :]
    show = show[: show.index("};")]
    assert "refreshEntries([entry.id])" in show
    assert "loadEntries()" not in show
    # flashEntry (which clears search, category and Favourites) only when the note's card is not on screen.
    assert show.index("noteRowFor(entry.id)") < show.index("flashEntry(entry.id)")
    assert "if (!(" in show
