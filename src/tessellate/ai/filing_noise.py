"""Words that say when or how much, never what a note is about (L-general-873).

"KPMG interview Tuesday 10am, level 12, ... Bring ID" filed under Courses & Study on "10am",
"level" and "id"; a quotation on "best" and "time". A bare number, a clock time, an ordinal, a day or month
name and a few filler words are left out of a note's words (`lexical_filing.tokens`), for the
notes the notebook holds and the note being filed alike, so they neither vote nor count as evidence.
"""

from __future__ import annotations

import re

_WHEN = (
    "monday tuesday wednesday thursday friday saturday sunday "
    "january february march april june july august september october november december "
    "jan feb mar apr jun jul aug sep sept oct nov dec "
    "today tonight tomorrow yesterday morning afternoon evening"
).split()
_FILLER = "id level best time times hour hours minute minutes works".split()
NOISE = frozenset(_WHEN + _FILLER)
#: "10am", "4pm", "3rd", "2nd", "12th".
_CLOCK = re.compile(r"^\d{1,2}(?::\d{2})?(?:am|pm)$|^\d{1,2}(?:st|nd|rd|th)$")


def is_noise(word: str) -> bool:
    return word in NOISE or word.isdigit() or bool(_CLOCK.match(word))


def fold(word: str) -> str:
    """A light plural and past-tense fold: "squats" is "squat", "rostered" is "roster"."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    if len(word) > 6 and word.endswith("ed") and not word.endswith("eed"):
        return word[:-2]
    return word
