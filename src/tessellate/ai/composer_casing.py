"""A label written the way the notes write it (L-chat-491).

A leaf: the frame, the digest and the chip subject all read it, so it imports nothing of theirs."""

from __future__ import annotations

import re


def own_casing(label: str, texts) -> str:  # noqa: ANN001
    """`label` as the first of `texts` writes it ("aws" is "AWS", "japan" is "Japan"); a label already
    carrying a capital, or one the texts only write in lower case, is returned as it came (L-chat-491)."""
    if not label or not label.islower():
        return label
    pattern = re.compile(rf"(?<!\w){re.escape(label)}(?!\w)", re.I)
    hits = [hit.group(0) for text in texts for hit in pattern.finditer(str(text or "")) if not hit.group(0).islower()]
    return next((h for h in hits if sum(c.isupper() for c in h) > 1), hits[0] if hits else label)
