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
    assert "sizeDashWidgets.placed = { shape, cols: columnOf };" in body
    # Only an edit (order, width, the set of cards) or a new column count chooses columns again.
    assert "kept.shape !== shape" in body
    assert "card.dataset.widget" in body and 'classList.contains("wide")' in body


def test_a_drag_reorder_places_the_cards_again() -> None:
    body = _fn("dashDragOverCard")
    assert body.index("grid.insertBefore(dragged, ref);") < body.index("sizeDashWidgets();")
