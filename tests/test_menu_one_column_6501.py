"""Source text: the two inset rules are CSS; the column itself was measured in the running app (L-ui-modernisation-6501).

A command row inside a section was inset twice (the section's padding and its
own), 12.8px right of the section's label; a note straight in the list was not
inset at all, 12.8px left of the row under it.
"""

from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/07-whiteboard-misc.css").read_text()


def _rule(selector: str) -> str:
    start = CSS.index(f"\n{selector}")
    return CSS[CSS.index("{", start) + 1 : CSS.index("}", start)]


def test_a_row_in_a_section_is_not_inset_twice():
    body = _rule(".doc-dock-menu-list .dock-menu-section > .doc-dock-menu-item")
    assert "margin-inline: calc(-1 * var(--space-5));" in body
    assert "width: auto;" in body


def test_a_label_straight_in_the_list_takes_the_row_inset():
    start = CSS.index(".doc-dock-menu-list .dock-menu-section,\n.dock-menu-list > .dock-arrange-folded,")
    block = CSS[start : CSS.index("}", start)]
    assert ".dock-menu-list > .dock-menu-label," in block
    lazy = (Path(__file__).resolve().parents[1] / "frontend/css/library-lazy.css").read_text()
    assert "padding: var(--space-3) var(--space-5);" in lazy.split(".library-overview:not(:empty) {")[1].split("}")[0]
