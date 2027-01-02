"""Source text: the tab, its lazy module and its help are wiring that a browser run only sees when shown.

Notes, Promises: what `tests/test_promises.py` and `tests/test_promises_ask.py` cannot reach, being drawn.
"""

from __future__ import annotations

import re

from tessellate.ai import help_chat
from tests._app_js import app_js_text, frontend_text, index_html_text


def test_the_tab_its_section_and_its_help_are_there():
    html = index_html_text()
    assert re.search(r'<button role="tab" data-section="promises"[^>]*aria-controls="promises"', html, re.S)
    assert '<section class="card hidden" id="promises" aria-labelledby="promises-heading">' in html
    assert 'data-help-for="promises-help-body"' in html and 'id="promises-help-body"' in html


def test_the_view_is_lazy_and_shown_by_its_event():
    js = app_js_text()
    assert 'LAZY_MODULES.promisesView = ["/css/goals-lazy.css", "/css/promises-lazy.css", "/js/status-late.js", "/js/list-kit.js", "/js/promises-view.js"]' in js
    # one line for the three lazy sub-tabs: the module and the event are named from the sub-tab
    assert 'if (["goals", "tasks", "promises"].includes(name)) {' in js
    assert "const show = new Event(`${name}:show`);" in js
    assert "ensureModule(`${name}View`).then((ok) => ok && document.dispatchEvent(show) && show.drawn)" in js
    assert '"notes-promises": { tab: "notes", open: () => showNotesSection("promises")' in js


def test_a_sentence_is_text_and_opens_its_note_there():
    view = frontend_text("promises-view.js")
    assert "innerHTML" not in view
    assert "openNoteAtPassage(said.entry_id, said.quote)" in view


def test_every_word_on_a_promise_has_an_undo_that_puts_it_back():
    view = frontend_text("promises-view.js")
    assert "offerUndo(LABEL[next], SAID[next], () => send(back).then(() => load()).then(back_to), () => send(next).then(() => load()))" in view
    #: A promise a note had settled needs only the word taken back; one a tick had settled is ticked again.
    assert 'return item.settled?.by === "note" ? "clear" : "done";' in view


def test_the_sub_tab_a_link_opens_scrolls_into_the_strip():
    js = frontend_text("navigation-tabs.js")
    lazy = js[js.index("function showLazyNotesSection") : js.index("function showNotesSection")]
    #: Forty pixels short of it, or clear of the arrow that stands over the strip's end.
    assert "strip.scrollLeft = tab.offsetLeft - Math.max(40, under + 8)" in lazy
    assert "const drawing = showLazyNotesSection(name);" in js


def test_the_brief_puts_what_is_open_before_the_notes():
    js = frontend_text("reminder-notify.js")
    assert js.index('listOf("Promises", brief.promises') < js.index('listOf("Last notes", brief.notes')
    #: What is open is enough for a brief, and so is a contact (L-general-8508).
    assert "brief.promises.length || brief.contacts.length ? brief : null" in js


def test_the_guide_knows_the_promises_tab():
    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "promises")
    for said in ("Settled", "Came up again", "Gone quiet", "Set aside", "Undo", "Private", "Brief"):
        assert said in topic["body"], said


def test_a_long_list_comes_a_page_at_a_time():
    view = frontend_text("promises-view.js")
    assert "&limit=${limit}&offset=${offset}" in view and '"Show more"' in view


def test_an_empty_column_says_so_in_its_own_words_in_every_list():
    view = frontend_text("promises-view.js")
    sides = view[view.index("const SIDES") : view.index("const EMPTY")]
    for state in ("open", "quiet", "settled", "dropped"):
        assert len(re.findall(rf'\b{state}: "', sides)) == 2, state
    assert "Nothing here." not in view
    #: "Nobody owes you anything" is not so when only one person is shown.
    assert "Nothing here with ${them}." in view


def test_a_name_is_wide_enough_to_press_and_stays_inside_its_row():
    css = frontend_text("css/promises-lazy.css")
    rule = css[css.index(".promise-head .promise-who {") :].split("}")[0]
    assert "min-width: var(--target-min)" in rule and "* -1" not in rule


def test_due_guesses_are_asked_in_the_open_view_only_with_four_answers_and_an_undo():
    """Source text: drawn by the browser, and there is no unit harness for this view."""
    view = frontend_text("promises-view.js")
    assert 'view.state === "open" && !view.person && asked && (asked.due.length || asked.later_total || asked.score)' in view
    for state in ("right", "wrong", "partly", "dropped"):
        assert f'["{state}", "ph:' in view
    assert 'offerUndo(label, said, () => send(item.state || "clear").then(() => load()).then(back_to)' in view
    assert 'focusBack(guessRows(), item.id, control)' in view
    assert "`Written ${dayWords(item.at)}`" in view
    assert '"/promises/guesses/asked"' in view and "document.hidden" in view


def test_answered_guesses_are_under_settled_and_the_rest_under_set_aside():
    """Source text: drawn by the browser, and there is no unit harness for this view."""
    view = frontend_text("promises-view.js")
    assert 'view.state === (one.state === "dropped" ? "dropped" : "settled")' in view
    assert "if (told.length) root.append(toldGuesses(told));" in view
