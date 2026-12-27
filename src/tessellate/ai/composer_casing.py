"""A label written the way the notes write it (L-chat-491).

A leaf: the frame, the digest and the chip subject all read it, so it imports nothing of theirs."""

from __future__ import annotations

import re


_SMALL = frozenset("a an and as at by for from in of on or the to with".split())


def title_cased(text: str) -> bool:
    """A name written as one: "A Pattern Language", "Ways of Seeing". "Buy Pigeon paint" is not, nor is one word."""
    first, *rest = re.findall(r"[A-Za-z][\w'’-]*", text) or [""]
    said = [w for w in rest if w.lower() not in _SMALL]
    return bool(said) and first[:1].isupper() and all(w[0].isupper() for w in said)


def own_casing(label: str, texts) -> str:  # noqa: ANN001
    """`label` as the first of `texts` writes it ("aws" is "AWS", "japan" is "Japan"); a label already
    carrying a capital, or one the texts only write in lower case, is returned as it came (L-chat-491)."""
    if not label or not label.islower():
        return label
    pattern = re.compile(rf"(?<!\w){re.escape(label)}(?!\w)", re.I)
    hits = [hit.group(0) for text in texts for hit in pattern.finditer(str(text or "")) if not hit.group(0).islower()]
    return next((h for h in hits if sum(c.isupper() for c in h) > 1), hits[0] if hits else label)


def is_name(label: str, texts) -> bool:  # noqa: ANN001
    """Whether the notes write `label` as a name: with a capital wherever they say it. "Priya" is one; "pottery", which
    opens one note and sits inside another, is a topic."""
    said = re.compile(rf"(?<!\w){re.escape(label)}(?!\w)", re.I) if label else None
    hits = [hit.group(0) for text in texts for hit in said.finditer(str(text or ""))] if said else []
    return bool(hits) and all(hit[0].isupper() for hit in hits)
