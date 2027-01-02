"""The one word count of a note (L-chat-7403), kept by the note's text (L-general-2207): the words of its body, so its
title line, list marks and ticked boxes are not counted. Cards, graph, timeline and answers read it; the page's twin is
`noteWords` (settings-wiring.js).

Statistics counted every note on every call (290k regex calls at 1,200 notes); an edited note has new
text, so it counts afresh, and a huge one is counted but not kept."""

from __future__ import annotations

import re

from tessellate.core import cjk, text_memo
from tessellate.core.lazyre import lazy_compile

KEPT_CHARS = 20_000

#: `[^\W_]` is exactly `str.isalnum` (letters and digits, not the underscore); a
#: compiled search per token is a quarter faster than `any(c.isalnum() ...)`.
_HAS_ALNUM = lazy_compile(r"[^\W_]").search


#: A ticked box holds a letter and is no word: ticking a task off added one to the note.
_TICKED = frozenset(("[x]", "[X]"))


#: "1." and "2)" at a line's start are list marks, like a bullet, though they hold a digit.
_NUMBERED = re.compile(r"^[ \t]*\d{1,9}[.)](?=[ \t])", re.M)


def _count(text: str) -> int:
    body = _NUMBERED.sub("", re.sub(r"\A\s*#{1,6}[ \t][^\n]*", "", text))
    #: A script with no spaces counts by character, as every other count does (N15).
    if cjk.has(body):
        return cjk.word_count(body)
    return sum(1 for token in body.split() if _HAS_ALNUM(token) and token not in _TICKED)


#: Room for every note there is: read in order past its size, a cache drops each row just before it is asked for again.
kept = text_memo.by_text(32768)(_count)


def count(text: str) -> int:
    return kept(text) if len(text) <= KEPT_CHARS else _count(text)
