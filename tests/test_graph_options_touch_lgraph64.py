"""Source text: the touch floor is a media-query rule, read from the map's own stylesheet.

L-graph-64: on a 390x844 phone the map's options sheet held six pickers 30px tall (Layout, Shape, Colour, Size and
the minimap's two) against the 44px a finger needs; its switches and sliders already met it.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "graph-lazy.css"


def test_a_fingers_picker_meets_the_touch_floor() -> None:
    text = CSS.read_text(encoding="utf-8")
    blocks = re.findall(r"@media \(pointer: coarse\) \{(.*?)\n\}", text, re.S)
    rules = [b for b in blocks if re.search(r"\.graph-options select\s*\{[^}]*height:\s*max\(var\(--control-h\),\s*44px\)", b)]
    assert rules, "no coarse-pointer rule gives .graph-options select a 44px floor"
