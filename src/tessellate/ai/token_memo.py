"""Remember the last long texts a function was asked about (L-general-2066).

A save tokenises one note a dozen times (19 calls, 0.74 s for 450k characters); the same text comes back each time.
The result is copied out, so a caller may change its list. Short texts are not remembered: they cost less than the lookup.
"""

from __future__ import annotations

import functools
from collections import Counter
from collections.abc import Callable

LONG = 20000


def long_texts(function: Callable[[str], list[str]]) -> Callable[[str], list[str]]:
    remembered = functools.lru_cache(maxsize=4)(lambda text: tuple(function(text)))

    @functools.wraps(function)
    def wrapper(text: str) -> list[str]:
        return list(remembered(text)) if len(text or "") > LONG else function(text)

    return wrapper


def word_counts(words: list[str]) -> dict[str, float]:
    """Each word's count, first seen first, in one pass: `list.count` per distinct word was quadratic, 60,000 words
    by 3,000 distinct on a 450k-character note, 4 s of its 7 s create (L-general-2100)."""
    return {word: float(n) for word, n in Counter(words).items()}
