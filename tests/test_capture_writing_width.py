"""Source text: no browser here, and a column span is only read in the stylesheet.

Capture's writing box takes the whole card at 1100px and up. The shut format
strip makes the composer a two-column grid. It spanned the textarea by id, but
the editor wraps that textarea in `.gutter-wrap`, so the wrapper fell into the
narrow `auto` column: a 260px writing box (measured at 1440px, 1126px after).
"""
import re
from pathlib import Path

CSS = (Path(__file__).parents[1] / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_every_child_spans_but_the_foot_and_strip():
    start = CSS.index("/* Capture: the shut format strip ends the tools row. */")
    block = CSS[start : CSS.index("/* Ask: full width", start)]
    block = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    rules = dict(re.findall(r"^  (\.[^\n{]+) \{\n([^}]*)\}", block, re.M))
    assert [s for s, body in rules.items() if "grid-column: 1 / -1;" in body] == [".note-composer > *"]
