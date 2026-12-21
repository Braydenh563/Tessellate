"""Remember the last long texts a function was asked about (L-general-2066).

A save tokenises one note a dozen times (19 calls, 0.74 s for 450k characters); the same text comes back each time.
The result is copied out, so a caller may change its list. Short texts are not remembered: they cost less than the lookup.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

LONG = 20000


def long_texts(function: Callable[[str], list[str]]) -> Callable[[str], list[str]]:
    remembered = functools.lru_cache(maxsize=4)(lambda text: tuple(function(text)))

    @functools.wraps(function)
    def wrapper(text: str) -> list[str]:
        return list(remembered(text)) if len(text or "") > LONG else function(text)

    return wrapper
