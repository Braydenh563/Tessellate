"""Source text: the pixel edge is a browser measurement, so this reads the CSS rule. The record card's "3 links" and "Around this note" rows sit on the card's text edge (L-chat-714, INBOX 1908 e).
Measured in the running app (Ask, "gym routine"): the words were 7.4px right of the card text (876.2 against 868.8);
after the pull-out both are 868.8. The browser measurement is a sweep; this keeps the rule from being dropped."""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "reply-kit-lazy.css").read_text(encoding="utf-8")


def test_the_toggle_steps_out_by_its_own_padding():
    rule = re.search(r"li\.record-card > \.record-links-toggle \{(?P<body>[^}]*)\}", CSS)
    assert rule, "the record card toggle rule moved"
    body = rule.group("body")
    pad = re.search(r"padding:\s*var\(--space-1\) var\((--space-\d)\)", body)
    pull = re.search(r"margin-inline-start:\s*calc\(-1 \* var\((--space-\d)\)", body)
    assert pad and pull and pad.group(1) == pull.group(1), body
