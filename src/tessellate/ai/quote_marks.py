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


def quoted(words: str) -> str:
    """The one way an answer quotes a note's words or a name: “words”, their own marks turned (`inner_quotes`)."""
    return f"“{inner_quotes(words)}”"


def nested(line: str) -> str:
    """A finished line whose names were put between “ ” as they are: each quoted part as `quoted` writes it, so a name
    that holds its own marks ("Put ““Never let” poster” on the whiteboard") is not quoted twice. A line whose marks do
    not pair stays as it is."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(line):
        if ch == "“":
            depth += 1
            if depth == 1:
                out.append(line[start:i])
                start = i + 1
        elif ch == "”":
            depth -= 1
            if depth < 0:
                return line
            if depth == 0:
                inside = line[start:i]
                out.append(quoted(inside) if len(_INNER_MARK.findall(inside)) > 1 else f"“{inside}”")
                start = i + 1
    return line if depth else "".join([*out, line[start:]])
