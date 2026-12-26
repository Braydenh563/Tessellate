"""INBOX 1300 C27: "The ui structure and formatting and placement of this
properties button in the graph node popup needs to be fixed, redesigned and
improved".

Since 2026-12-22 the properties are rows of one table with the tags and the
topic, and Add property is its last row (tests/test_graph_card_rows_1222.py).

Measured before (`d2/probe-popup.js`, 1440x900, a note with no properties): a
lone ghost "Properties" button, 117x32, its icon indented past the popup's
text edge, between the topic chip and the note's text with 0px between it and
the text field, so it read as a heading for the text.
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


def test_the_properties_are_rows_and_their_action_is_the_last() -> None:
    #: Intent moved (owner, 2026-12-22): the head with its count was a third style in the card's foot, so the table
    #: carries the tags, the topic and the properties, and the one action is its last row.
    popup = index_html_text()
    popup = popup[popup.index('<div id="graph-popup"') : popup.index('<div id="graph-new"')]
    assert "graph-popup-props-head" not in GRAPH + CSS + popup
    assert popup.index("</dl>") < popup.index('id="graph-popup-addprop"')
    assert "openNotePropertiesSheet(entry)" in _function(GRAPH, "renderGraphPopupProps")


def test_the_section_stands_off_the_notes_text() -> None:
    #: Intent moved (2026-12-22): the words come first, so what is known about the note stands off them from below.
    about = _rule(".graph-popup-about")
    assert "margin-top: var(--space-" in about and "border-top: 1px solid var(--divider)" in about
    popup = index_html_text()
    popup = popup[popup.index('<div id="graph-popup"') : popup.index('<div id="graph-new"')]
    assert popup.index('id="graph-popup-content"') < popup.index('id="graph-popup-tags"') < popup.index('id="graph-popup-props"')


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
    assert "with Add property under them" in chat
