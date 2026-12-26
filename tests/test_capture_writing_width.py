"""Capture's writing box takes the whole card at 1100px and up.

The shut format strip makes the composer a two-column grid. It spanned the
textarea by id, but the editor wraps that textarea in `.gutter-wrap`, so the
wrapper fell into the narrow `auto` column: a 260px writing box (measured at
1440px).
"""
import re
from pathlib import Path

CSS = (Path(__file__).parents[1] / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
GRID = ".note-composer:has(> .note-toolbar.is-collapsed)"


def test_every_child_spans_but_the_foot_and_strip():
    # Source text: no browser here; a span by child id is what missed the wrapper.
    start = CSS.index("/* Capture: the shut format strip ends the tools row. */")
    block = CSS[start : CSS.index(".note-composer > #entry-title", start)]
    spans = [s.strip() for s in re.findall(r"([^{}]+)\{\s*grid-column: 1 / -1;", block)]
    assert [s.split("*/")[-1].strip() for s in spans] == [f"{GRID} > *"]
