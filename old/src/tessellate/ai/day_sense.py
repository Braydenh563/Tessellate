"""Whether a note's "today" or "Tuesday" tells the day of something, or is part of a rule, a name or a pattern.

"Handed in the essay today" is dated by the note, so an answer read later says "on 14 November". "The rule is
last-writer-wins today" still holds, "the Tuesday run" is a name for every week's run, and "what tomorrow needs"
is no day at all: pinned to a date, each said something the note does not (audit 1222). Asked before a day word
is replaced, by the digest's `_pin` and `realise.pin_deictic`.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_WEEKDAY = lazy_compile(r"(?:mon|tues|wednes|thurs|fri|satur|sun)day$", re.I)
_OWNED = lazy_compile(r"\b(?:the|a|an|my|your|our|his|her|its|their|each|every|one|no|\w+['’]s)\s+$", re.I)
#: A word that carries the sentence on past the day ("the Tuesday after Easter"), so the weekday is no noun's name.
_GOES_ON = lazy_compile(
    r"\s*(?:$|[^\w\s]|(?:after|before|of|when|that|which|and|or|at|by|in|on|to|from|until|till|is|was|will|\d\w*)\b)", re.I)
_ASKED = lazy_compile(r"\b(?:what|how|where|whether|if|than|whatever|however)\s+$", re.I)
#: A standing fact in the present: a thing (never "you" or a person's day), its verb, and what it is.
_STANDS = lazy_compile(
    r"(?:^|[.;:]\s+)(?:the|our|your|this|each|every|all|a|an)\s(?:(?!\b(?:you|i|he|she|they|we)\b)[^.;:,])*?"
    r"\b(?:is|are|has|have|uses?|needs?|means?|works?|takes?|supports?|allows?|lacks?|holds?|keeps?)\s+"
    r"(?!(?:in|at|on|off|out|away|back|here|there|due|closed|open|over|not|from|with|to|down|up|late|sick|ill)\b|\w+(?:ing|ed)\b)\S[^.;:,]*$", re.I)


def tells_the_day(text: str, start: int, end: int) -> bool:
    """False when the day word at `text[start:end]` names no one day ("the Tuesday run", "what tomorrow needs")."""
    before = text[:start]
    if _ASKED.search(before):
        return False
    return not (_WEEKDAY.match(text[start:end]) and _OWNED.search(before) and not _GOES_ON.match(text, end))


def still_stands(text: str, start: int, end: int) -> bool:
    """Whether "today" at `text[start:end]` closes a standing fact ("The rule is last-writer-wins today"): it is
    said "as of" its day, in the present, and never as something over."""
    return text[start:end].lower() == "today" and bool(_STANDS.search(text[:start]))
