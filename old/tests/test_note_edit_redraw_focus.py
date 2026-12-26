"""Source text: the caret hand-off happens inside a browser redraw, which needs a running page; the behaviour is measured by scratchpad/ui-sweeps/noteeditrerender.js (CI), so this pins the code that does it.

A list redraw keeps the edit form's caret (notes.spec.js:61 on CI, #224).

Filing's refresh just after a capture redrew the list with the edit form open; the form was rebuilt
and the caret in it went with the old one, so nothing was focused and the editor never mounted.
The redraw hands the caret to the new form's body (`focusBodyAfterRender`); the tag field is left to\n`restoreNoteControl`, since a late re-focus of it reopened its list (notes.spec.js:132).
Driven in scratchpad/ui-sweeps/noteeditrerender.js (5 of 5 lost the caret before, 0 after).
"""

import re

from tests._app_js import app_js_text

JS = app_js_text()


def _render_entries() -> str:
    start = JS.index("function renderEntries(appendOnly = false) {")
    return JS[start : JS.index("const keep = grown ? null : resetNoteList(list);", start)]


def _typing() -> str:
    #: The hand-off itself (`noteWindow.typing`), split from the draw with the form it keeps while words are typed.
    start = JS.index("noteWindow.typing = (held, id) => {")
    return JS[start : JS.index("\n};\n", start)]


def test_a_redraw_with_the_form_focused_gives_the_new_form_the_caret():
    body = _render_entries()
    assert "const held = document.activeElement;" in body
    body = _typing()
    assert re.search(r'held\?\.closest\?\.\(`#entry-list > li\[data-id="\$\{id\}"\]`\)', body)
    assert "focusBodyAfterRender = id;" in body
    # Only the body is handed on: a late re-focus of the tag field opened its list (notes.spec.js:132).
    assert '(held.matches(".note-edit-box") || held.closest(".note-surface"))' in body
    assert "focusTagsAfterRender" not in body


def test_an_append_only_draw_leaves_the_caret_alone():
    # A grown list keeps its rows (and the form), so it must not re-aim the caret.
    assert "noteWindow.typing(held, grown ? null : editing)" in _render_entries()
    assert "const li = id !== null &&" in _typing()
