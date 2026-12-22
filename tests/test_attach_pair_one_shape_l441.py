"""Source text: Attach is the first control of the composer's one row, at every
width (it was a second button beside the picture button, moved about by
phone-shell.js; the picture upload is now the first row of its panel), so the
row's one-shape rule in 04-chat-dock-appearance.css must reach it (L441).

Measured before: #attach-image 999px (the dock pill), #attach-note 4.8px (the
plain button corner), side by side at y 713.
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css" / "04-chat-dock-appearance.css"


def test_attach_takes_the_corner_of_the_row_it_stands_in():
    css = re.sub(r"/\*.*?\*/", "", CSS.read_text(encoding="utf-8"), flags=re.S)
    rule = next(m for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css) if "border-radius: var(--radius-md)" in m.group(2) and ".chat-dock-controls>.chat-tool-group>button" in m.group(1))
    selectors = [s.strip() for s in rule.group(1).split(",")]
    assert ".chat-dock-bar>.note-picker>button" in selectors
