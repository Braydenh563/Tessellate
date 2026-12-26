"""A list, and a count, said in a sentence, each written once: "A, B and C"; "1 note", "2 notes"."""

from __future__ import annotations

from collections.abc import Sequence


def listed(items: Sequence[str], word: str = "and") -> str:
    """`items` as one phrase, the last joined by `word` ("and" or "or"); "" for none.

    `ai/realise.join_items` is the one to call where an item can itself hold "and"."""
    return f"{', '.join(items[:-1])} {word} {items[-1]}" if len(items) > 1 else "".join(items)


def numbered(n: int, noun: str) -> str:
    """"1 note", "2 notes", "3 categories": the figure with its noun in the right number.

    `ai/realise.counted` is the one that says the count in words ("two notes")."""
    if n == 1:
        return f"{n} {noun}"
    return f"{n} {noun[:-1]}ies" if noun.endswith("y") and noun[-2:-1] not in "aeiou" else f"{n} {noun}s"
