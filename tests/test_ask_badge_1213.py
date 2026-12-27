"""Source text: the badge and its panel are drawn and wired in the browser, so the builder they share is pinned.

Ask's badge no model wrote opens its explanation, as Chat's does.

The owner, 2026-12-13: "the ask tab composer badge isnt clickable for the
tooltip liek the compsoer badges on the chat". Measured at :8801, 1024 wide:
the chip is a button, a press and a resting pointer each open the panel, the
head stays one 32px row at 356px.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def _grab(source: str, pattern: str) -> str:
    match = re.search(pattern, source, re.S | re.M)
    assert match, pattern
    return match.group(0)


def test_the_ask_badge_no_model_wrote_is_the_chat_badge_button():
    """The owner, 2026-12-13: "the ask tab composer badge isnt clickable for the tooltip like the composer badges
    on the chat". One builder makes both: Chat's head chip and Ask's `#answered-by` (a button with the same
    `data-help-for` panel and hover); a model's name or "asked <time>" stays a plain chip."""
    kit = frontend_text("js/reply-kit.js")
    assert re.search(r"function replyByBadge\(chip, kind, words\)", kit)
    builder = _grab(kit, r"^( *)function replyByBadge\(.*?^\1\}\n")
    for part in ("replyByHelpPanel(kind)", "wireHelpPopover(chip, panel)", "replyByHover(chip, panel)", "data-help-for"):
        assert part in builder, part
    assert "replyByBadge(chip, kind, said[0])" in _grab(kit, r"^( *)function replyByline\(.*?^\1\}\n")
    assert re.search(r"Object\.assign\(Kit, \{[^}]*\breplyByBadge\b", kit)
    ground = frontend_text("js/answer-ground.js")
    setter = _grab(ground, r"^( *)function setAnsweredBy\(.*?^\1\}\n")
    assert "setAnsweredBy(text, full, kind" in setter
    assert 'createElement(kind ? "button" : "span")' in setter
    assert "ReplyKit.replyByBadge(chip, kind, text)" in setter
    compose = frontend_text("js/ask-compose.js")
    assert re.search(r'setAnsweredBy\("Composer, from your notes", "[^"]+", "notes"\)', compose)
    history = frontend_text("js/ask-history.js")
    #: Still two arguments, so a plain chip with no kind; the words now say from where too (L-chat-7910).
    assert "setAnsweredBy(`${from}asked ${when}`, from ? `${from}asked ${when}` : `Asked ${when}`);" in history


def test_the_guide_says_the_badge_opens():
    from tessellate.ai.help_chat import HELP_TOPICS

    assert any("press the badge to read how" in str(t["body"]) for t in HELP_TOPICS)


def test_a_badge_scrolled_under_a_resting_mouse_opens_nothing():
    """An answer's arrival scrolls its badge under the mouse, and the browser calls that `mouseenter`: the card opened over
    the chat box and took the caret (seen 2026-12-27 at 390). Only a mouse that moves asks, and typed words keep the keyboard."""
    hover = _grab(frontend_text("js/reply-kit.js"), r"^( *)function replyByHover\(.*?^\1\}\n")
    assert 'badge.addEventListener("mouseenter"' not in hover
    assert 'badge.addEventListener("mousemove", moved)' in hover and "event.movementX || event.movementY" in hover
    assert "typing.focus({ preventScroll: true })" in hover
