"""Source text: the batch bar's menus are built only after a selection in the
running app, so the words are read where they are written.

One verb per action across one note and many (L-ui-modernisation-332): an act
the note menu and the batch bar both offer is named the same in both.
"""

from tests._app_js import frontend_text

ENTRY = frontend_text("entry-menu.js")
SKILLS = frontend_text("skills.js")
MORE = frontend_text("batch-more.js")
BATCH = SKILLS + MORE


def test_shared_acts_use_the_note_menus_words():
    for word in ("Move to category", "Download .md", "Archive", "Move to bin"):
        assert f" {word}\"" in ENTRY, word
    assert '"ph:folder-open Move to category"' in SKILLS
    assert '"ph:download-simple Download .md"' in MORE


def test_the_batch_bar_drops_the_other_words():
    assert '"ph:folder-open Move to"' not in SKILLS
    assert "Export as Markdown" not in MORE
