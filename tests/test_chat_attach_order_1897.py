"""Source text: the rule is CSS order, which only a layout engine renders. L-chat-1897: the phone strip's attach group draws in the order it is tabbed.

The mode group takes `order: 2` once it holds a persona or model picker; the
attach group kept `order: -1`, so it was drawn first and tabbed last (WCAG 2.4.3).
"""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css"


def _order(text, selector_tail):
    m = re.search(re.escape(selector_tail) + r"\s*\{([^}]*)\}", text)
    assert m, selector_tail
    o = re.search(r"order:\s*(-?\d+)", m.group(1))
    return int(o.group(1)) if o else None


def test_attach_group_follows_mode_group_order():
    text = (CSS / "07-whiteboard-misc.css").read_text()
    mode = _order(text, "> .chat-tool-group-mode > .select-shell) > .chat-tool-group-mode")
    attach = _order(text, "> .chat-tool-group-mode > .select-shell) > .chat-tool-group-attach")
    assert mode is not None and attach is not None
    assert attach >= mode
