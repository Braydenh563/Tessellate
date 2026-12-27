"""Source text: the code and table bar's pill rules, since heights, gaps and seams are measured by a browser sweep, not a unit test.

The owner, 2026-12-13, two dark screenshots ("can you clean this up? on both
the tables and in full screen"): the wrap toggle a filled circle, Copy with a
partial arc on its left, a divider only between Copy and the ⋯, the X in a
circle of its own. Measured by the session sweep `pill.js` (1440, dark) before:
item heights 28, 36, 36, 28 (toggle, Copy, ⋯, X) in a 40px pill; the seam was
`box-shadow: inset 1px 0 0` on a fully rounded button, which follows the
button's curve and draws an arc, not a line.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THEMES = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
MISC = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")


def _bare(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _rule(text: str, selector: str) -> str:
    """Every declaration block whose selector list names `selector`, joined."""
    found = [m.group(2) for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", _bare(text)) if selector in [s.strip() for s in m.group(1).split(",")]]
    assert found, f"no rule for {selector}"
    return "\n".join(found)


def test_every_item_in_the_pill_is_one_height() -> None:
    """Source text: heights are measured by the sweep; this keeps the one height every item reads."""
    item = _rule(THEMES, ".code-actions > .code-copy")
    assert "height: var(--target-min)" in item and "min-height: 0" in item
    square = _rule(THEMES, ".code-actions > .code-copy.icon-only")
    assert "width: var(--target-min)" in square and "min-width: 0" in square and "padding-inline: 0" in square
    kebab = _rule(MISC, ".code-actions > .menu-wrap > :is(button).kebab-opener.icon-only")
    assert "height: var(--target-min)" in kebab and "width: var(--target-min)" in kebab
    assert "height: 100%" not in kebab


def test_no_seams_inside_the_pill() -> None:
    """A hairline drawn as an inset shadow on a round button is an arc; the items are spaced instead, by a token: 2px left two buttons touching on a phone (gaps.js)."""
    bare = _bare(THEMES)
    assert ".code-actions > * + .code-copy" not in bare and ".code-actions > * + .menu-wrap" not in bare
    assert "gap: var(--space-1)" in _rule(THEMES, ".code-actions")


def test_the_pressed_toggle_is_the_recipe_soft_fill() -> None:
    """Source text: the pressed colour is the recipe's, measured by the sweep in both themes."""
    pressed = _rule(THEMES, '.code-actions > .code-copy[aria-pressed="true"]')
    assert "background: var(--accent-soft)" in pressed and "color: var(--accent-text)" in pressed
