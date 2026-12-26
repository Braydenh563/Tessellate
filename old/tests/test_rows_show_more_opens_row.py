"""Source text: the click handler is one closure inside `entryItem`, so only its words can be asserted here; the behaviour is measured in the running app.

In the compact rows view, "Show more" opens the row (the owner's bug, lane sm).

The rows view clamps a closed row's preview to one line in CSS; only `li.row-expanded` lifts that. The toggle used to
flip `expandedNotes` and its label alone, so the label read "Show less" and the preview stayed one line. Measured in
the running app (1440 and 390, dark): the preview was 22.8px before and after; now the row opens in place through
`toggleRowExpanded` (598.3px preview at 1440, 590.8 at 390) and closes again on "Show less".
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARD = (ROOT / "frontend" / "js" / "entry-card.js").read_text(encoding="utf-8")
ROW_CSS = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")


def _handler() -> str:
    block = re.search(r'rowOn\(toggle, "click", \(\) => \{.*?\n      \}\);', CARD, re.S)
    assert block, "the Show more toggle's click handler moved"
    return block.group(0)


def test_show_more_opens_the_row_in_rows_view() -> None:
    handler = _handler()
    assert 'li.closest("#entry-list.is-rows")' in handler
    assert "expandedRows.has(entry.id) !== expandedNotes.has(entry.id)) toggleRowExpanded(entry.id)" in handler


def test_toggle_reports_its_state_to_assistive_tech() -> None:
    #: `label()` runs when the toggle is drawn and on every press, so the attribute never lags the words.
    label = re.search(r"const label = \(\) => \((toggle\.setAttribute\([^;]*?\)), expandedNotes", CARD)
    assert label and 'toggle.setAttribute("aria-expanded", String(expandedNotes.has(entry.id)))' in label.group(0)
    assert "toggle.textContent = label();" in _handler()


def test_only_an_opened_row_lifts_the_one_line_clamp() -> None:
    # The CSS half of the contract the handler relies on: the clamp is on every row, the opened row undoes it.
    assert re.search(r"\.entry-list\.is-rows \.entry-content \{[^}]*-webkit-line-clamp: 1;", ROW_CSS)
    opened = re.search(r"\.entry-list\.is-rows li\.row-expanded \.entry-content \{([^}]*)\}", ROW_CSS)
    assert opened and "display: block" in opened.group(1) and "overflow: visible" in opened.group(1)
