"""The word count behind `composer_frame.note_words`, kept by the note's text (L-general-2207).

Statistics counted every note on every call (290k regex calls at 1,200 notes); an edited note has new
text, so it counts afresh, and a huge one is counted but not kept."""

from __future__ import annotations

import re

from tessellate.core import cjk, text_memo
from tessellate.core.docmeta import block_end
from tessellate.core.lazyre import lazy_compile

KEPT_CHARS = 20_000

#: `[^\W_]` is exactly `str.isalnum` (letters and digits, not the underscore); a
#: compiled search per token is a quarter faster than `any(c.isalnum() ...)`.
_HAS_ALNUM = lazy_compile(r"[^\W_]").search


#: A ticked box holds a letter and is no word: ticking a task off added one to the note.
_TICKED = frozenset(("[x]", "[X]"))


def _count(text: str) -> int:
    body = re.sub(r"\A\s*#{1,6}[ \t][^\n]*", "", text[block_end(text):] if text.startswith("---") else text)
    words = [token for token in body.split() if _HAS_ALNUM(token) and token not in _TICKED]
    #: A script with no spaces counts by character, as every other count does (N15).
    return cjk.word_count(" ".join(words)) if cjk.has(body) else len(words)


kept = text_memo.lru(4096)(_count)


def count(text: str) -> int:
    return kept(text) if len(text) <= KEPT_CHARS else _count(text)
