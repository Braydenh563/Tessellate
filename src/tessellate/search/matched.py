"""Which words of a thing a search found it by, as the thing writes them.

The index matches a word by its stem, its other spelling and its start ("moms" finds "Mum's"), and with no model by a
related word ("insurance" finds "budget"). A result that does not show which word it was looks like a wrong answer, so
the quoted line is cut around that word, the word is marked in it, and a related one is named.
"""

from __future__ import annotations

import re
from functools import lru_cache

from tessellate.ai import note_rank, variants
from tessellate.core import cjk
from tessellate.search import query

#: Marks sent with one result: past this a line is all marks.
MAX_MARKS = 8
#: A word shorter than this never counts as the start of a longer one ("an" is not "answer").
PREFIX_MIN = 3

_WORD = re.compile(r"[^\W_]+(?:[,.'\u2019](?=[^\W_])[^\W_]+)*")
#: What a line opens with that is its layout, not its words: a heading, a quote, a bullet, a tick box.
_LAYOUT = re.compile(r"^\s*(?:(?:#{1,6}|>+|[-*+]|\d+[.)])\s+)*(?:\[[ xX]\]\s+)?")


@lru_cache(maxsize=4096)
def _stem(word: str) -> str:
    return note_rank.word_keys([word])[0]


def _spellings(term: str) -> set[str]:
    """`term` and every other form the index is asked for with it (`variants.fts_group`)."""
    return {word.lower() for word in _WORD.findall(variants.fts_group(term)) if word != "OR"} | {term.lower()}


class Finder:
    """One search's words, ready to be looked for in many texts."""

    def __init__(self, terms: list[str]) -> None:
        #: What holds no word the index keeps ("c++", "the") was found as it stands, and is looked for so.
        letters = [term for term in terms if not query.search_terms(term, numbers=True)]
        terms = [term for term in terms if term not in letters]
        self._whole = {spelling for term in terms for spelling in _spellings(term)}
        self._stems = {_stem(word) for word in self._whole}
        self._starts = tuple(term.lower() for term in terms if len(term) >= PREFIX_MIN)
        #: A script without spaces, and a name with a mark in it, are found as they stand.
        self._parts = [*letters, *(term for term in terms if cjk.has(term) or not term.isalnum())]

        self._known: dict[str, bool] = {}

    def holds(self, word: str) -> bool:
        """Whether `word` is one of them. A text says the same few words over and over, so each is worked out once."""
        if (known := self._known.get(word)) is None:
            known = self._known[word] = self._is_one(word)
        return known

    def _is_one(self, word: str) -> bool:
        low = word.lower().replace("\u2019", "'")
        bare = low.removesuffix("'s").replace(",", "")
        return low in self._whole or bare in self._whole or low.startswith(self._starts) or _stem(bare) in self._stems

    def spans(self, text: str):  # noqa: ANN201
        """`(start, words)` of each match in `text`, first to last."""
        low = text.lower()
        for part in self._parts:
            if (at := low.find(part.lower())) >= 0:
                yield at, text[at : at + len(part)]
        if self._whole:
            for match in _WORD.finditer(text):
                if self.holds(match[0]):
                    yield match.start(), match[0]

    def first(self, text: str) -> int:
        """Where the first match starts, or -1."""
        return next((at for at, _word in self.spans(text)), -1)

    def words(self, text: str) -> list[str]:
        """The words of `text` that match, once each, as written."""
        found: dict[str, str] = {}
        for _at, word in self.spans(text):
            found.setdefault(word.lower(), word)
            if len(found) == MAX_MARKS:
                break
        return list(found.values())


def near(text: str, terms: list[str]) -> str:
    """The word of `text` nearest in meaning to a term that is not itself there ("budget" for "insurance"), or ""."""
    from tessellate.ai import related_terms  # noqa: PLC0415

    #: Each word once: every related word was looked for through the whole text, three seconds on a long document.
    written: dict[str, str] = {}
    for word in _WORD.findall(text):
        written.setdefault(word.lower(), word)
    for term in terms:
        if not term.isalnum() or cjk.has(term):
            continue
        for word in related_terms.related(term):
            if word.isalnum() and not cjk.has(word):
                finder = Finder([word])
                said = written.get(word.lower()) or next((w for w in written.values() if finder.holds(w)), "")
            else:
                found = re.search(r"\b" + r"\s+".join(map(re.escape, word.split())) + r"\b", text, re.I)
                said = found[0] if found else ""
            if said:
                return said
    return ""


def prose(body: str, title: str) -> str:
    """`body` as words to quote from: without its layout marks, and without the first line when that is the title."""
    lines = [_LAYOUT.sub("", line, count=1).strip() for line in body.splitlines()]
    lines = [line for line in lines if line]
    if len(lines) > 1 and " ".join(lines[0].split()).lower() == " ".join(_LAYOUT.sub("", title, count=1).split()).lower():
        lines = lines[1:]
    return " ".join(lines)
