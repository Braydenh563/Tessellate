"""Source text: what the tick draws is a stylesheet rule.

L-ui-modernisation-3247: while choosing, an unticked box is empty; its faint check read as ticked."""

from __future__ import annotations

from pathlib import Path

LAZY = Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css"


def test_choosing_empties_every_unticked_box() -> None:
    css = LAZY.read_text(encoding="utf-8")
    assert ".is-choosing .library-card-tick:not(:checked, :hover, :focus-visible)::after {\n    content: none;" in css
