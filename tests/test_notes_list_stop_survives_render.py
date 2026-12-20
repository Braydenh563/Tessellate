"""Source text: the roving stop is wired across three files and a render, which the measured sweep (`git show bee85d1:scratchpad/ui-sweeps/noteroving.js`) covers in a browser. The Notes list is one Tab stop and it stays on the same note across a re-render (L-ui-modernisation-499).

`entryListSetStop` (note-cards.js) is the one roving helper the Notes list and the Timeline's rows share: the stop card lends
its controls to Tab, every other card's are `tabindex="-1"`. A render builds new `<li>`s, so the focus fell to `<body>` and
`applyEntryListTabOrder` put the stop back on the first card: a person six cards down lost their place on every
search keystroke or sort. The list now remembers the stop's note id.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text

JS = app_js_text()


def _body(name: str) -> str:
    start = JS.index(f"function {name}(")
    depth = 0
    for i in range(JS.index("{", start), len(JS)):
        depth += JS[i] == "{"
        depth -= JS[i] == "}"
        if depth == 0:
            return JS[start : i + 1]
    raise AssertionError(name)


def test_the_stop_helper_remembers_which_note_holds_it():
    body = _body("entryListSetStop")
    assert "stopId" in body and "dataset" in body
    assert "li.tabIndex = li === stop ? 0 : -1" in body


def test_a_render_restores_the_stop_on_the_same_note_id():
    body = _body("applyEntryListTabOrder")
    assert "stopId" in body
    assert "list.dataset.stopId" in body and "holder || remembered || items[0]" in body


def test_a_click_or_tab_into_a_card_makes_it_the_stop():
    wire = _body("initEntryListKeyboardNav")
    assert re.search(r"focusin.{0,300}entryListSetStop\(", wire, re.S)


def test_the_timeline_and_the_notes_list_share_the_one_helper():
    """Source text: sharing one helper is a fact about the files, which a browser run cannot tell from two copies that behave alike."""
    assert "applyEntryListTabOrder" in JS[JS.index("//: ") :] and JS.count("function entryListSetStop(") == 1
    assert JS.count("function applyEntryListTabOrder(") == 1
