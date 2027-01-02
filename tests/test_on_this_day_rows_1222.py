"""Source text: the widget is drawn from the page's loaded notes, so the test pins which row it is built on.

The owner, 2026-12-22, of On this day: "this widget doesnt look right in its items and it doesnt render attachments or
images". It drew its own rows: a boxed stamp over the note's text run together with its picture's markup. It uses the
shared note row now (title, words, the picture or the file), so a fix to that row reaches it."""

from tests._app_js import frontend_text


def _widget() -> str:
    js = frontend_text("dashboard-activity.js")
    return js[js.index("function renderOnThisDayWidget") : js.index("**Writing pace.**")]


def test_on_this_day_is_built_from_the_shared_note_row():
    body = _widget()
    assert "miniEntryList(body, shown.map((row) => row.entry)" in body
    assert "noteLabel(" not in body and 'createElement("li")' not in body


def test_a_pictures_markup_is_never_the_rows_words():
    js = frontend_text("dashboard-cards.js")
    row = js[js.index("function miniEntryList") : js.index("async function renderPinnedWidget")]
    words = row[row.index("const raw = entry.is_private") : row.index("noteRowImage(entry)")]
    assert r'.replace(/!\[[^\]\n]{0,300}\]\([^)\n]{1,500}\)/g, "")' in words
    assert "firstNoteImage.mark.exec(entry.content" in row, "a note that is only a picture is named by it"
