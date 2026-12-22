"""INBOX 1300 C27: "The ui structure and formatting and placement of this
properties button in the graph node popup needs to be fixed, redesigned and
improved".

Since 2026-12-22 the section is drawn only when there are properties. A heading
over nothing took a row between the title and the words, so with none the
action stands alone at the end of the tags' line, after the note's words.

Measured before (`d2/probe-popup.js`, 1440x900, a note with no properties): a
lone ghost "Properties" button, 117x32, its icon indented past the popup's
text edge, between the topic chip and the note's text with 0px between it and
the text field, so it read as a heading for the text. Now the properties are a
section: a small-caps "Properties" head with its count and the action (Add
when there are none, Edit when there are) at the row's end, the table under
it, and the section spaced off the text field.
"""

from tests._help_text import help_chat_text
import re
from pathlib import Path
from tests._app_js import index_html_text, with_pieces

ROOT = Path(__file__).resolve().parent.parent
GRAPH = with_pieces("graph.js")
CSS = (ROOT / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")


def _function(text: str, name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


def _rule(selector: str) -> str:
    at = CSS.index(selector + " {")
    return CSS[at : CSS.index("}", at)]


def test_the_properties_are_a_section_with_a_head_and_its_action_at_the_end() -> None:
    body = _function(GRAPH, "renderGraphPopupProps")
    assert "graph-popup-props-head" in body and "graph-popup-props-label" in body
    #: Intent moved (the 2026-12-22 card redesign): alone beside the tags, the action says what it adds.
    assert '"ph:plus Add property"' in body and '"ph:pencil-simple Edit"' in body
    # The action names what it does to a screen reader, not only "Add".
    assert "aria-label" in body
    head = _rule(".graph-popup-props-head")
    assert "justify-content: space-between" in head
    label = _rule(".graph-popup-props-label")
    assert "text-transform: var(--label-case)" in label and "var(--text-sm)" in label


def test_the_section_stands_off_the_notes_text() -> None:
    assert "align-items: stretch" in _rule(".graph-popup-props")
    #: Intent moved (2026-12-22): the words come first, so what is known about the note stands off them from below.
    about = _rule(".graph-popup-about")
    assert "margin-top: var(--space-" in about and "border-top: 1px solid var(--divider)" in about
    popup = index_html_text()
    popup = popup[popup.index('<div id="graph-popup"') : popup.index('<div id="graph-new"')]
    assert popup.index('id="graph-popup-content"') < popup.index('id="graph-popup-tags"') < popup.index('id="graph-popup-props"')


def test_no_properties_take_no_row() -> None:
    body = _function(GRAPH, "renderGraphPopupProps")
    assert 'classList.toggle("is-empty", !count)' in body
    assert "count ? [head, table] : [edit]" in body, "none: the action alone, no heading over nothing"
    assert "flex: none" in _rule(".graph-popup-props.is-empty")


def test_the_words_do_not_repeat_the_title() -> None:
    """The card's head is the note's name, so the heading the note opens on is not drawn again under it
    until the caret is on it (measured at 1440: the same title twice, 14px and 25px, 96px apart)."""
    lines = GRAPH[GRAPH.index("function titleLines(") :]
    lines = lines[: lines.index("async function graphPopupTitleLine(")]
    assert "view.hasFocus && caret" in lines, "the caret brings the line back, so it is still where the title is edited"
    assert "sameName(" in lines and "#{1,6}" in lines, "only a heading that is the title; a plain first line stays"
    assert "await graphPopupTitleLine()" in GRAPH


def test_the_guide_names_the_new_action() -> None:
    chat = help_chat_text()
    assert "with a Properties button" not in chat
    assert "Edit beside its Properties heading, or Add property by its tags" in chat
