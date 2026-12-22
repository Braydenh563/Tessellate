"""How far one typed word is from another, by the keys: what `spelling`, `line_reading` and the tools' names measure a slip with.

The word list is searched with it a few thousand words at a time, so `_within` gives up on a word as soon as it is too far.
"""

from __future__ import annotations

from functools import lru_cache

#: QWERTY neighbours: a slip to the next key is a cheaper edit than any other.
KEY_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
_NEAR: dict[str, set[str]] = {}
for _r, _row in enumerate(KEY_ROWS):
    for _c, _key in enumerate(_row):
        near = _NEAR.setdefault(_key, set())
        for dr in (-1, 0, 1):
            rr = _r + dr
            if 0 <= rr < len(KEY_ROWS):
                for dc in (-1, 0, 1):
                    cc = _c + dc
                    if (dr or dc) and 0 <= cc < len(KEY_ROWS[rr]):
                        near.add(KEY_ROWS[rr][cc])


_SOUNDS = frozenset(frozenset(pair) for pair in ("dt", "bp", "gk", "sz", "ck", "cs", "fv"))


def _sub_cost(a: str, b: str) -> float:
    if a == b:
        return 0.0
    if b in _NEAR.get(a, ()):
        return 0.5
    #: Letters that sound alike are mixed up by ear ("instand", "bolier" no, "seperate").
    return 0.6 if frozenset((a, b)) in _SOUNDS else 1.0


def _gap_cost(word: str, i: int) -> float:
    """The cost of adding or dropping the i-th letter (1-based)."""
    return 0.4 if i > 1 and word[i - 1] == word[i - 2] else 0.5 if word[i - 1] in "aeiou" else 1.0


@lru_cache(maxsize=1024)
def _sub_costs(a: str) -> dict[str, float]:
    """`_sub_cost` of `a` for each other letter it costs less than 1 to have meant."""
    return {b: cost for b in "abcdefghijklmnopqrstuvwxyz" if (cost := _sub_cost(a, b)) < 1.0} | {a: 0.0}


@lru_cache(maxsize=4096)
def _gap_costs(word: str) -> tuple[float, ...]:
    return tuple(_gap_cost(word, i) for i in range(1, len(word) + 1))


def _within(a: str, b: str, most: float) -> float:
    """`distance` when it is `most` or less, else some number above `most`: two rows that are all above it (a swap
    looks back two) end the sum, which most of the list's words do in their first letters."""
    drops, adds = _gap_costs(a), _gap_costs(b)
    before: list[float] = []
    above = [float(j) for j in range(len(b) + 1)]
    was_over = False
    for i, letter in enumerate(a, 1):
        costs, drop, last = _sub_costs(letter), drops[i - 1], a[i - 2] if i > 1 else ""
        here = float(i)
        row, prev = [here], ""
        for j, other in enumerate(b):
            here = min(above[j + 1] + drop, here + adds[j], above[j] + costs.get(other, 1.0))
            if prev and prev == letter and last == other and before[j - 1] + 0.6 < here:
                here = before[j - 1] + 0.6
            row.append(here)
            prev = other
        over = min(row) > most
        if over and was_over:
            return most + 1.0
        before, above, was_over = above, row, over
    return above[-1]


@lru_cache(maxsize=65536)  # L-chat-364: a pasted word repeated 3,000 times was 3,000 identical searches
def distance(a: str, b: str) -> float:
    """Weighted edit distance: a neighbouring key 0.5, a swap of two letters
    0.6, a doubled letter added or dropped 0.4, a vowel 0.5, anything else 1."""
    return _within(a.lower(), b.lower(), 1e9)
