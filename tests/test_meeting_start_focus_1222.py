"""Source text: where the caret lands after Start the meeting is page JS that needs a browser.

After "Start the meeting" the first words typed go into the note (audit b3).

`flashEntry` focused the card from its animation frame, after the editor had
taken the caret, so typing ran the list's shortcuts instead. Measured by hand
in the running app: `document.activeElement` was the `li` at 0.4 to 4 s.
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR, app_js_text, with_pieces


def test_a_jump_leaves_focus_in_an_open_editor():
    body = app_js_text().split("async function flashEntry(", 1)[1].split("\n}\n", 1)[0]
    assert re.search(r'if \(!card\.classList\.contains\("is-editing"\)\) card\.focus\(', body)


def test_a_started_meeting_opens_after_the_jump_with_the_caret_under_notes():
    source = (JS_DIR / "meetings.js").read_text(encoding="utf-8")
    make = source.split("const make = async", 1)[1].split("const recordButton", 1)[0]
    assert make.index("await flashEntry(made.id)") < make.index("await openNoteEditor(made.id)")
    assert "meetingCaretUnderNotes(made.id)" in make


def test_a_redraw_keeps_the_caret_in_the_open_note():
    """One start in three, filing redrew the list after the caret was placed and the words went to the end."""
    assert "to.setSelectionRange(selectionStart, selectionEnd)" in with_pieces("notes-list-view.js")
    assert "renderEditForm.caret?.(entry.id, surface)" in with_pieces("note-edit-panels.js")
