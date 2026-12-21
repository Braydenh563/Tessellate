"""A list entry the question names is answered by that entry (L-chat-2236)."""
from __future__ import annotations

import re

from tessellate.ai import composer
from tessellate.ai.composer_digest_sentences import Fact

#: A list entry is a line of a few words, bulleted or not ("Netflix 12.99").
_ENTRY_WORDS = 8


def _one_item(held: list[Fact], about: set[str], subject: set[str], kind: str) -> list[Fact]:
    """A list entry the question names ("how much is Netflix", "how much is the gym" over a bills list) is
    answered by that entry, not by the list's first lines and "Also:" the rest (L-chat-2236). Only a fact asked
    for, and only when the note is not itself about the subject: "what do I know about my bills" keeps its list."""
    if kind == "overview" or not subject or any(composer._holds(st, about) for st in subject):
        return held

    def entry(f: Fact) -> bool:
        return f.sentence.kind == "item" or len(f.sentence.words) <= _ENTRY_WORDS

    def says(f: Fact) -> set[str]:
        return set(f.sentence.words) | {composer._stem(w) for w in re.findall(r"[a-z0-9']+", (f.label or "").lower())}

    named = [f for f in held if entry(f) and any(composer._holds(st, says(f)) for st in subject)]
    entries = [f for f in held if entry(f)]
    if not named or len(named) == len(entries):
        return held
    return [f for f in held if not entry(f) or f in named]

