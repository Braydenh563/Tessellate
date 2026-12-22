"""Source text: the rule is DOM order and the absence of a CSS `order`, which only a layout engine renders.
L-chat-1897: the composer's row draws in the order it is tabbed (WCAG 2.4.3).

The phone strip gave the mode group `order: 2` and the attach group followed it so neither was drawn first
and tabbed last. The row is one line in one DOM order now (attach, tools, mode, options, Send), so nothing in
it may take an `order` at all.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "css"


def test_attach_group_follows_mode_group_order():
    for sheet in sorted(CSS.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        for rule in re.finditer(r"(?:(?<=[{}])|\A)([^{}]*\.chat-dock-(?:bar|controls)[^{}]*)\{([^{}]*)\}", text):
            assert not re.search(r"(?<![\w-])order\s*:", rule.group(2)), f"{sheet.name}: {rule.group(1).strip()}"


def test_the_row_reads_attach_tools_mode_send():
    html = (ROOT / "frontend" / "surfaces" / "chat.html").read_text(encoding="utf-8")
    bar = html[html.index('class="chat-dock-bar"') :]
    places = [bar.index(f'id="{ident}"') for ident in ("attach-note", "web-search-toggle", "chat-mode-seg", "chat-dock-more-btn", "chat-send")]
    assert places == sorted(places), places
