"""Source text: a click with a modifier needs a browser; the facet wiring is read here, the behaviour was measured in the app.

L-documents-2043: Alt+click adds a cursor (measured: three Alt+clicks gave 3 ranges, typing `// ` wrote it on all three lines);
Shift+Alt and a drag still makes a column (3 ranges over 3 lines). Rename symbol (F2) and the colour swatch were already built."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_alt_click_adds_a_range_and_the_column_drag_needs_shift() -> None:
    view = (JS / "documents-view.js").read_text(encoding="utf-8")
    assert "clickAddsSelectionRange.of((event) => event.altKey" in view
    assert "event.altKey && event.shiftKey && event.button === 0" in view
    assert 'crosshairCursor({ key: "Shift" })' in view


def test_rename_symbol_and_colour_swatches_exist() -> None:
    assert "async function docRenameSymbol" in (JS / "documents-code-tools.js").read_text(encoding="utf-8")
    assert "cm-color-swatch" in (JS / "documents-code-emmet.js").read_text(encoding="utf-8")
