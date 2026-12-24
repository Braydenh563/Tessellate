"""A topic switch said as an opener ("ok back to the trip, who's going?") is
read as the question with the topic put back in ("who's going for the trip?"),
so "back" is never searched for (L-chat-737)."""

from __future__ import annotations

import re

_SWITCH = re.compile(
    r"^\s*(?:(?:ok(?:ay)?|right|so|anyway|alright|now)[, ]+)?(?:going )?back to\s+"
    r"(?P<topic>(?:the|my)\s+[^,:?]{2,40}?)\s*[,:]\s+(?P<ask>\S.*)$",
    re.I,
)


def strip(question: str) -> str:
    """The question with a "back to X," opener folded in, or unchanged."""
    found = _SWITCH.match(question)
    if not found:
        return question
    ask = found.group("ask").rstrip(" ?.!")
    return f"{ask} for {found.group('topic').strip()}?"
