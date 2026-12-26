"""Source text: a hit area is measured only in a browser; this pins the stylesheet rules that give it.

Chat's inline controls meet the target floor (L-ui-modernisation-352).

Measured with `elementFromPoint` at 1440x900 and 390x844 touch: the citation
mark (10x13) already took 28 and 44 through its overhang; the "who wrote it"
badge took 20, because its `overflow: hidden` clipped the shared overhang;
`#chat-jump-latest` took 34 on a phone and `#chat-title` 24 (a click renames).
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(name: str, selector: str) -> str:
    text = (CSS / name).read_text(encoding="utf-8")
    match = re.search(re.escape(selector) + r" \{([^}]*)\}", text)
    assert match, selector
    return match.group(1)


def test_the_reply_badge_clips_with_a_margin_so_its_overhang_still_hits():
    """Source text: hit testing is a browser fact; the sweep measures 28 high at 1440 in a browser."""
    body = _rule("reply-kit-lazy.css", "button.reply-by")
    assert "overflow: clip" in body
    assert "overflow-clip-margin" in body and "--target-min" in body


def test_the_jump_pill_and_the_chat_title_reach_the_floor():
    """Source text: the heights are stylesheet facts; the sweep measures 44 on a phone in a browser."""
    assert "min-block-size: var(--target-min)" in _rule("02-chat-graph.css", ".chat-jump-latest")
    assert "line-height: var(--target-min)" in _rule("04-chat-dock-appearance.css", ".chat-toolbar #chat-title")


def test_the_reply_badge_is_painted_24px_and_the_touch_floor_on_touch():
    """L-chat-2224: measured 173x20 and 148x20 (touch); now 24 and 44 high (`scratchpad` probe, 1440 and 390 touch)."""
    css = (CSS / "reply-kit-lazy.css").read_text(encoding="utf-8")
    assert "button.reply-by.chip.item-label {\n  min-block-size: 1.5rem;" in css
    assert "@media (pointer: coarse) {\n  button.reply-by.chip.item-label {\n    min-block-size: var(--target-min);" in css
