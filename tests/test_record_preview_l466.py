"""Source text: the preview's line count and fade are CSS the test client cannot
lay out; the browser measurement follows.

L-chat-466 (the owner, 2026-12-12): a Matching records card showed one
line of the note, cut short, and "connections...." (the clamp's ellipsis
after a full stop). Measured before on a seeded notebook: 2 lines, 113 of
249 characters at 1440 and 68 at 390. After: three lines, cut at a line and
faded, with no ellipsis glyph to double a stop."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAZY_CSS = (ROOT / "frontend" / "css" / "reply-kit-lazy.css").read_text(encoding="utf-8")
CLAMPED = r":is\(#raw-results, \.records-cards\) > li\.record-card > \.entry-content\.entry-clamped \{([^}]*)\}"


def _rule() -> str:
    found = re.search(CLAMPED, LAZY_CSS)
    assert found, "the record card's own clamp rule is missing"
    return found.group(1)


def test_record_cards_show_three_lines():
    assert "--note-preview-lines: 3;" in LAZY_CSS
    assert "max-height: calc(var(--note-preview-lines) * 1lh);" in _rule()


def test_no_line_clamp_ellipsis_to_double_a_full_stop():
    rule = _rule()
    assert "-webkit-line-clamp: none;" in rule and "line-clamp: none;" in rule
    assert "text-overflow" not in rule


def test_the_last_line_fades_instead():
    rule = _rule()
    assert rule.count("transparent") == 2, "both the prefixed and plain mask fade the last line"
    assert "bottom / 100% 1lh no-repeat" in rule
