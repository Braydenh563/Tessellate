"""A correction read against the turn before (decision 35, L-chat-737).

"no, the gym one", "not that one, the running note", "I meant the dentist note": the turn before
answered from the wrong note. `read` gives the question to ask again and the words of the note to
put first, or None when the turn is not a correction.
"""

from __future__ import annotations

import re

from tessellate.ai import repair_turn, when as when_words, yes_no
from tessellate.ai.composer_ask import _stem, _words, subject_terms
from tessellate.ai.composer_body import _asked_span
from tessellate.core.lazyre import lazy_compile

#: Closing quote and "?" come off in code (the CodeQL note on `composer_dialogue._MEANT`).
_CORRECTION = lazy_compile(
    r"^\s*(?:no|nope|not that(?: one)?|wrong one|not quite)[,.!]?\s+(?:i meant\s+|i mean\s+|the one about\s+)?(?P<x>\S.*)$"
    r"|^\s*i meant\s+(?P<x2>\S.*)$",
    re.I,
)


def read(text: str, previous: str) -> tuple[str, str] | None:
    """`(question, prefer)` for a correction, else None."""
    correction = _CORRECTION.match(text)
    #: "no, that's wrong" complains; it names no note to prefer (INBOX 1668 b).
    if not correction or repair_turn.is_repair(text) or yes_no.says(text):  # "no thanks" turns something down
        return None
    #: The second alternative ("I meant the dentist note") fills x2, not x.
    said = (correction.group("x") or correction.group("x2") or "").rstrip(" \t.?!")
    prefer = re.sub(r"^(?:the|my|that|this)\s+", "", said.strip(), flags=re.I)
    prefer = re.sub(r"\s(?:one|note|entry)$", "", prefer, flags=re.I).strip()
    return (corrected(previous, prefer), prefer) if prefer else None


def corrected(previous: str, prefer: str) -> str:
    """The question corrected: "no, I meant the golf one" after "what's my gym routine" asks "what's my
    golf", since the old subject's words would bring the wrong note back first (L-chat-737). A time
    ("what did I do on Saturday", then "no, the gym one") or a narrowing that keeps the subject's words
    is the same question with the named note put first."""
    span = _asked_span(previous, subject_terms(previous))
    if not span or when_words.find(span) or {_stem(w) for w in _words(prefer)} <= {_stem(w) for w in _words(span)}:
        return previous
    return previous.replace(span, prefer, 1)
