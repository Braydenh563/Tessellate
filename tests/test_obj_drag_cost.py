"""Picking a card up and dropping it must not restyle the page (L-general-3501): `cursor` inherits, so any
`html.obj-dragging` rule that reaches every element restyled about 2,000 of them twice a drag (187 ms at 4x
on 250 notes, 55 ms without it). The cursor comes from pointer capture instead.

Source text: the cost is in which rules exist and no layout engine runs here; the measured half is
CHANGELOG's line."""

from __future__ import annotations

import re

from tests._objmove_node import JS

CSS = JS.parent / "css"


def test_no_drag_rule_reaches_every_element() -> None:
    wide = []
    for sheet in CSS.glob("*.css"):
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        for selectors in re.findall(r"(?:(?<=[{}])|\A)([^{}]*obj-dragging[^{}]*)\{", text):
            for one in selectors.split(","):
                last = one.split()[-1] if one.split() else ""
                if "obj-dragging" in one and (last.startswith("*") or last in {"body", ":root", "html.obj-dragging"}):
                    wide.append(f"{sheet.name}: {one.strip()}")
    assert not wide


def test_the_carried_ghost_holds_the_cursor() -> None:
    script = (JS / "obj-drag.js").read_text(encoding="utf-8")
    assert "if (!g.touch) {" in script and "g.ghost.setPointerCapture(g.id)" in script
    css = (CSS / "objmove-lazy.css").read_text(encoding="utf-8")
    assert "cursor: grabbing" in css[css.index(".obj-ghost {") :].split("}")[0]
