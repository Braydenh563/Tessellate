"""A list said in a sentence, written once: "A", "A and B", "A, B and C"."""

from __future__ import annotations

from collections.abc import Sequence


def listed(items: Sequence[str], word: str = "and") -> str:
    """`items` as one phrase, the last joined by `word` ("and" or "or"); "" for none.

    `ai/realise.join_items` is the one to call where an item can itself hold "and"."""
    return f"{', '.join(items[:-1])} {word} {items[-1]}" if len(items) > 1 else "".join(items)
