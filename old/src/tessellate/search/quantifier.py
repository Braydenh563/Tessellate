"""The quantifier of a "how much" question, kept out of the words a note was matched on (L-chat-496)."""

from __future__ import annotations

import re

_HOW_MUCH = re.compile(r"\bhow\s+(much|many(?:\s+times)?)\b", re.I)


def without_quantifier(entries: list, match_info: dict, subject: str) -> list:
    """"how much is my rent": "much" asks, it is no word to find in a note
    ("(matched: much)" on a small-talk note, L-chat-496). Dropped only from
    the word matches after the search: the search itself still reads every
    word, since its all-words-first rule would narrow "how much have I run
    this October" to the one note that says both."""
    asked = _HOW_MUCH.search(subject)
    if not asked:
        return entries
    said = set(asked.group(1).lower().split())
    kept = []
    for entry in entries:
        info = match_info.get(entry.id) or {}
        if info.get("terms"):
            info["terms"] = [t for t in info["terms"] if t.lower() not in said]
            if not info["terms"] and info.get("type") == "keyword":
                continue
        kept.append(entry)
    return kept
