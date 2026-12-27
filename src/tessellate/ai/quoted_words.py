"""What the person put in quotes, as a note spells it.

"Search my notes for 'Pen y Pas'" found the note that says "Pen-y-Pass", and a 1.5B with that note in front of it answered
that no note has an exact match (two runs of three, 2026-12-26). The search already knew they were one; now the note says so.
"""

from __future__ import annotations

import re

from tessellate.ai.close_names import alike

_QUOTED = re.compile(r"[\"“”]([^\"“”\n]{4,60})[\"“”]|(?<!\w)['‘]([^'‘’\n]{4,60})['’](?!\w)")
_WORD = re.compile(r"\w+")
#: One slip in nine letters is the same words ("Pen y Pas" is 0.95); "note three" and "note tree" at 0.94 differ by one
#: whole word, which is why each word must be near too.
_NEAR, _NEAR_WORD = 0.85, 0.7


def _spelt(phrase: str, content: str) -> str:
    wanted = [w.casefold() for w in _WORD.findall(phrase)]
    words = list(_WORD.finditer(content))
    best, found = _NEAR, ""
    for at in range(len(words) - len(wanted) + 1 if wanted else 0):
        window = words[at : at + len(wanted)]
        likeness = alike(" ".join(wanted), " ".join(w[0] for w in window))
        if likeness >= best and all(alike(a, b[0]) >= _NEAR_WORD for a, b in zip(wanted, window)):
            best, found = likeness, content[window[0].start() : window[-1].end()]
    return found


def hint(question: str, content: str) -> str:
    """" (my “Pen y Pas” is written “Pen-y-Pass” here)" for a quoted phrase the note has in another spelling, or ""."""
    for quoted in _QUOTED.finditer(question or ""):
        phrase = (quoted[1] or quoted[2]).strip()
        if phrase.casefold() not in (content or "").casefold() and (found := _spelt(phrase, content or "")):
            return f" (my “{phrase}” is written “{found}” here)"
    return ""
