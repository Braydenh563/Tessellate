"""Source text: a menu's offset is measured only in a running browser (anchorsmotion.js); this pins the CSS rule that gives it.

L-general-85: a menu opened from a point sits 5px from it, not 15 (the anchor had a line box)."""
import re

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "02-chat-graph.css"


def _rule(selector: str) -> str:
    text = CSS.read_text(encoding="utf-8")
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    assert match, selector
    return match.group(1)


def test_pointer_menu_wrap_and_anchor_are_block_without_a_line_box():
    """Source text: the wrap and the anchor are blocks with no line box (the rule L-ui-modernisation-60 wrote for the same fault)."""
    wrap = _rule(".pointer-menu-host > .menu-wrap")
    assert "display: block" in wrap and "line-height: 0" in wrap
    assert "display: block" in _rule(".pointer-menu-host > .menu-wrap > .pointer-menu-anchor.pointer-menu-anchor")
