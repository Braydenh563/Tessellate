"""Which of the person's own names a typed one is near (owner 2026-12-07, library utilisation, L-chat-397).

One place for the pick, scored by the bundled `rapidfuzz` rather than a standard-library SequenceMatcher at
each call site. `closest` takes the better of the plain ratio and the ratio with the words sorted, so "notes
meeting" finds "Meeting notes" (a plain ratio puts it at 54%, under every cutoff here) and a slip in the first
word or a lost space ("eading list", "Travelplans") still finds its name, which the sorted ratio alone misses.
Over 156 one-letter slips of ten category names it picks what the standard library did in every case. `alike`
is the plain ratio, for a single word that may be a slip of a name: 0 disagreements with SequenceMatcher at
the greeting's 0.72 line in 50,086 pairs.
"""

from __future__ import annotations

from rapidfuzz import fuzz, process


def alike(a: str, b: str) -> float:
    """How alike two words are, 0 to 1, case blind."""
    return fuzz.ratio(a.casefold(), b.casefold()) / 100


def _either_order(a: str, b: str, **kwargs: object) -> float:
    return max(fuzz.ratio(a, b, **kwargs), fuzz.token_sort_ratio(a, b, **kwargs))


def closest(wanted: str, names: list[str], cutoff: float = 0.6) -> str:
    """The name in `names` nearest `wanted`, or "" when none reaches `cutoff` (0 to 1)."""
    if not wanted or not names:
        return ""
    hit = process.extractOne(wanted, names, scorer=_either_order, processor=str.casefold, score_cutoff=cutoff * 100)
    return hit[0] if hit else ""
