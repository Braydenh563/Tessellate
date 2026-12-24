"""Source text: the drawing half is a browser check (sweep `sketchpad.js`); what is held here is which value goes where.

Quick sketch (the owner, 2026-12-23): "the drawing dot that follows the cursor is a little behind when I move", "what if
I want the caption to be longer or I want to write out a proper note below the sketch?", "the top row went onto two lines".
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

PAD = frontend_text("sketch-pad.js")
CSS = (Path(__file__).parents[1] / "frontend/css/sketch-pad.css").read_text(encoding="utf-8")


def _body(name: str) -> str:
    return PAD.split(f"function {name}(")[1].split("\n}\n")[0]


def test_a_mouse_carries_the_brush_as_the_system_cursor():
    """A page can draw a dot only where the pointer was; the system draws a cursor where it is."""
    cursor = _body("brushCursor")
    assert "stage.style.cursor" in cursor and "S.cursorKey === key" in cursor, "set once a look, not once a move"
    assert int(re.search(r"const CURSOR_MAX = (\d+);", PAD).group(1)) <= 128, "browsers drop a larger cursor picture"
    assert "crosshair" in cursor, "a cursor that does not load leaves one"
    assert 'e.pointerType === "mouse"' in PAD and "if (own || !tool.brush" in PAD, "a pen and a wide brush keep the ring"


def test_the_caption_is_a_note_that_grows():
    foot = _body("buildFoot")
    assert 'h("textarea", { rows: "1", class: "sp-caption"' in foot and "maxlength" not in foot.split("onkeydown")[0]
    assert "oninput: growCaption" in foot
    grow = _body("growCaption")
    assert "caption.scrollHeight" in grow and "if (caption.offsetHeight !== was && S.fitted) fit();" in grow
    box = CSS.split(".sp-root .sp-caption {")[1].split("}")[0]
    assert "max-height: min(14rem, 32vh);" in box, "a long note scrolls before it takes the page's room"
    assert "overflow-y: auto" in CSS.split(".sp-root .sp-caption.sp-long {")[1].split("}")[0]


def test_the_strip_gives_way_before_it_wraps():
    """980px: the width at which every tool and the last colours still stand on one row. Kept colours scroll past it."""
    assert 'media("(max-width: 979.98px), (pointer: coarse) and (max-width: 1099.98px)")' in PAD
    #: 2026-12-24: the palette and the kept colours are one row, and it is that row which gives way.
    row = CSS.split(".sp-root:not(.sp-fold) .sp-colour-row {")[1].split("}")[0]
    assert "overflow: auto hidden;" in row
    assert "min-width: 0;" in CSS.split("\n.sp-colour-row {")[1].split("}")[0]
