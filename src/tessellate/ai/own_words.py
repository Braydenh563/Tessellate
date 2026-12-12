"""The person's own words, which no typo fold rewrites (L-general-181).

"bunnings" (a shop in a receipt's reading) was read as "binnings" and
"signup" (a note's title) as "sign": a word the notebook holds is the
person's, never a slip. `search/own_vocabulary.protected` reads the notebook
and hands its words here; the speller (`spelling.fix`) and the app-words fold
(`meaning.fold_typo`) ask `holds` before they change a word. One notebook at
a time: a new reading replaces the last.
"""

from __future__ import annotations

from collections.abc import Iterable

_held: frozenset[str] = frozenset()


def remember(words: Iterable[str]) -> None:
    """Hold `words` (lower case); a frozenset is kept as given, so a caller
    can tell by `current() is` whether its reading is the one held."""
    global _held
    _held = words if isinstance(words, frozenset) else frozenset(word.lower() for word in words)


def current() -> frozenset[str]:
    return _held


def holds(word: str) -> bool:
    return word.lower() in _held


def clear() -> None:
    remember(())
