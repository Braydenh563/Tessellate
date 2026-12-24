"""Source text: the row is drawn by the palette in a browser; the rule is one comparison in it.

L-timeline-3167: Ctrl+K's Start a timer row said to press Ctrl+K to run it without the palette."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_a_palette_row_never_names_the_palettes_own_key():
    js = app_js_text()
    assert 'paletteKeys(match) === keysOr("palette", "the command palette") ? "" : paletteKeys(match)' in js
