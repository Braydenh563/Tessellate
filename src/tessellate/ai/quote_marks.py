"""The quote marks inside words that are about to be quoted."""

from __future__ import annotations

import re

_INNER_MARK = re.compile("[\"\u201c\u201d\u201e\u201f]")


def inner_quotes(words: str) -> str:
    """`words` as they sit inside “ ” (the owner, 2026-12-22: a banner line read ““Never let…”): a pair around the
    whole of them goes, since ours stands there, a pair inside them becomes single marks, and a mark whose partner
    was clipped away goes too."""
    marks = [m.start() for m in _INNER_MARK.finditer(words)]
    turned = dict.fromkeys(marks, "")
    whole = words.rstrip("….!?,;: ")
    if len(marks) == 2 and not words[: marks[0]].strip() and marks[1] >= len(whole) - 1:
        marks = []
    for first, last in zip(marks[::2], marks[1::2]):
        turned[first], turned[last] = "‘", "’"
    return "".join(turned.get(i, ch) for i, ch in enumerate(words)).strip()
