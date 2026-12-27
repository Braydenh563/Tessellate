"""Source text: the panel is drawn by the browser, so what can be asserted is that it follows the phone page's rule.

A tester: a note with no title read beside the page showed its first words twice, as the heading and as the text.
The head keeps them for a screen reader alone (`is-title-said`, as the phone's note page does).
"""

from tests._app_js import frontend_text


def test_a_name_that_is_the_first_words_is_shown_once():
    js = frontend_text("beside.js")
    note = js.split("note: {", 1)[1].split("document: {", 1)[0]
    assert 'classList.toggle("is-title-said"' in note and "startsWith(title.slice(0, 40))" in note
    show = js.split("function show(", 1)[1].split("what.draw(", 1)[0]
    assert 'classList.remove("is-title-said")' in show, "a document read after a note keeps its head"
