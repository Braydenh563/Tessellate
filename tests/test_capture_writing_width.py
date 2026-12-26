"""Source text: no browser in this suite. Capture's writing box takes the whole card at 1100px and up.

The shut format strip makes the composer a two-column grid. It spanned the
textarea by id, but the editor wraps that textarea in `.gutter-wrap`, so the
wrapper fell into the narrow `auto` column: a 260px writing box (measured at
1440px).
"""
from pathlib import Path

CSS = (Path(__file__).parents[1] / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_the_editor_wrapper_spans_the_grid():
    """Source text: no browser here, and the miss was one selector in one list."""
    start = CSS.index("/* Capture: the shut format strip ends the tools row. */")
    block = CSS[start : CSS.index(".note-composer > #entry-title", start)]
    assert ".note-composer > .gutter-wrap {\n    grid-column: 1 / -1;" in block
