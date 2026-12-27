"""A label heads an answer's line once, and only when it says something (L-chat-332).

"**How it went:** study group met", "**Prices:** last week, you spent" and a second "**Sunday:**" or "**Also:**" in one
answer were labels the composer made up or repeated. A label the note's own heading gave is kept the first time; one
the composer invented from a cue word, and any repeat, goes, leaving the sentence."""

from __future__ import annotations

from tessellate.ai import realise
import re

_LABEL = re.compile(r"^(?P<item>- )?\*\*(?P<label>[^*:\n]{2,40}):\*\*(?P<rest>[ \n].*)?$", re.S)


def _bare(rest: str) -> str:
    rest = rest.strip()
    return realise.opening(rest)


def once(shelves: list[list[str]], invented: frozenset[str]) -> None:
    """Strip invented and repeated labels from `shelves` (lists of lines), in the order they are told."""
    seen: set[str] = set()
    for lines in shelves:
        for i, line in enumerate(lines):
            found = _LABEL.match(line)
            if not found:
                continue
            label = found["label"].strip().lower()
            if label in invented or label in seen:
                if found["rest"] and found["rest"].strip():
                    lines[i] = (found["item"] or "") + _bare(found["rest"])
                continue
            seen.add(label)
