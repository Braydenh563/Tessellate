"""A prose line's marks: its salutation, doubled stops and first letter (L-chat-330, 331), moved out of composer_read.py."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: Only a heading's marks: the text after them is read in code, as a pattern
#: running on to the line's end backtracks over runs of whitespace (CodeQL).
_SALUTATION = lazy_compile(r"^(?:dear|hi|hello|hey)\s+(?:diary|journal|notebook)\s*[,:]\s*(?=\S)", re.I)
_REPEATED_STOP = lazy_compile(r"([!?])[!?]+")
#: A line of code ("rent = 280", "print(rent + food)") keeps its case: quoted as written, never raised as prose (L-chat-330).
_CODE_START = lazy_compile(r"^[a-z_][\w.]*(?:\(|\s*[-+*/]?=\s*\S)")


def _tidy_prose(text: str, kind: str) -> str:
    """Prose without its salutation and doubled stops (L-chat-331)."""
    return _REPEATED_STOP.sub(r"\1", _SALUTATION.sub("", text, count=1)) if kind == "prose" else text


def _raise_first(text: str) -> str:
    """The first letter raised, except on a line of code (L-chat-330)."""
    return text[0].upper() + text[1:] if text[0].islower() and not _CODE_START.match(text) else text
