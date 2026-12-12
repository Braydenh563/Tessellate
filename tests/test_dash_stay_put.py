"""Dashboard cards keep their column while the page scrolls (the owner, 2026-12-07).

"the calculator widget keeps moving from left to right every time I scroll up and down, widgets should
stay where they are positioned if not being edited". The grid placed its own cards (`row dense`), so any
card's height change re-packed every card: measured, 26 of 33 cards changed column after three grew and the
page scrolled (`scratchpad/ui-sweeps/dashstay.js`, 0 after). These read the placement's shape in the source
because the sweep needs a browser; the sweep is the behaviour check.
"""

from __future__ import annotations

from tests._app_js import frontend_text

DASH = frontend_text("dashboard.js")


def _fn(name: str) -> str:
    start = DASH.index(f"function {name}(")
    return DASH[start : DASH.index("\n}\n", start) + 3]


def test_each_card_is_placed_in_a_kept_column() -> None:
    body = _fn("sizeDashWidgets")
    assert "card.style.gridColumn = " in body and "card.style.gridRowStart = " in body
    # Only an edit (order, width, the set of cards) or a new column count chooses columns again: the
    # columns are kept per shape (L-ui-modernisation-403 made it a map of shapes, keyed by widget name).
    assert "const columnOf = placed.get(shape) || new Map();" in body
    assert "card.dataset.widget" in body and 'classList.contains("wide")' in body


def test_a_drag_reorder_places_the_cards_again() -> None:
    body = _fn("dashDragOverCard")
    assert body.index("grid.insertBefore(dragged, ref);") < body.index("sizeDashWidgets();")


def test_a_card_still_loading_does_not_fix_the_columns() -> None:
    """L-ui-modernisation-403, the owner: "the widget layout looked different so I went to edit layout,
    but then canceled it and it looked different after that without changing anything". The columns were
    chosen once at the 1.2s settle, when slow widgets were still skeletons, and kept; the redraw after Done
    chose them again with every card drawn. Measured with widget data held 2s: 6 of 11 cards in another
    column after Done, while the reload kept the skeleton's columns (`scratchpad/ui-sweeps/dashstay.js` phase
    four). A card on its skeleton (`aria-busy` on its body) is part of the shape, so its drawing places the
    cards again; a shape seen before (the view after Done) takes its columns back by widget name, not by
    card element."""
    body = _fn("sizeDashWidgets")
    assert 'hasAttribute("aria-busy")' in body
    shape = body[body.index("const shape = ") :].split("\n", 1)[0]
    assert "busy[i]" in shape
    assert "columnOf.get(card.dataset.widget)" in body and "columnOf.set(card.dataset.widget, col)" in body
    assert "columnOf.get(card)" not in body
    assert "sizeDashWidgets.placed = new Map();" in DASH
